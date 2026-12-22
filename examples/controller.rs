//! Host equivalent of EmulationController. One reader per event device.
use std::sync::atomic::{AtomicBool, Ordering};
use std::{
    env,
    io::{self, BufRead, Read, Write},
    net::TcpStream,
    thread,
    time::{Duration, Instant},
};
use tinkertoy_rs::wire::*;
static STOP: AtomicBool = AtomicBool::new(false);
fn connect(port: &str) -> io::Result<TcpStream> {
    // Three emulator processes may start listening at different times.
    let addr = ("127.0.0.1", port.parse::<u16>().map_err(io::Error::other)?);
    let deadline = Instant::now() + Duration::from_secs(5);
    let stream = loop {
        match TcpStream::connect(addr) {
            Ok(stream) => break stream,
            Err(e) if e.kind() == io::ErrorKind::ConnectionRefused && Instant::now() < deadline => {
                thread::sleep(Duration::from_millis(50));
            }
            Err(e) => return Err(e),
        }
    };
    stream.set_nodelay(true)?;
    stream.set_write_timeout(Some(Duration::from_secs(10)))?;
    Ok(stream)
}
fn relay(mut from: TcpStream, mut to: TcpStream, source: u16) -> io::Result<()> {
    loop {
        let mut data = [0; 8];
        let mut filled = 0;
        while filled < data.len() {
            if STOP.load(Ordering::Acquire) {
                return Ok(());
            }
            match from.read(&mut data[filled..]) {
                Ok(0) => return Err(io::Error::other("device disconnected")),
                Ok(n) => filled += n,
                Err(e)
                    if matches!(
                        e.kind(),
                        io::ErrorKind::WouldBlock
                            | io::ErrorKind::TimedOut
                            | io::ErrorKind::Interrupted
                    ) =>
                {
                    continue
                }
                Err(e) => return Err(e),
            }
        }
        match decode(data) {
            Some((kind, sp)) if kind == source => println!("stack {kind} {sp:#x}"),
            Some((DRY | WET, _)) if source == 0 => {
                to.write_all(&data)?;
                println!("forward {}", if data[2] == 5 { "dry" } else { "wet" })
            }
            Some((ACK, _)) if source == 1 => {
                to.write_all(&data)?;
                println!("forward ack")
            }
            Some((EMPTY, _)) if source == 1 => println!("empty"),
            _ => eprintln!("unexpected device frame {data:?}"),
        }
    }
}
fn benchmark(stream: &mut TcpStream, count: usize, delay: u64) -> io::Result<()> {
    let mut input = *b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\0\0\0\0";
    input[28..].copy_from_slice(&100u32.to_le_bytes());
    let mut expected = b"POST /moisture HTTP/1.1\r\nHost: localhost:10086\r\n\r\n".to_vec();
    expected.extend_from_slice(&input[28..]);
    let mut times = Vec::with_capacity(count);
    let mut data = [0; 54];
    for i in 0..count {
        if i > 0 {
            thread::sleep(Duration::from_millis(delay))
        }
        let start = Instant::now();
        stream.write_all(&input)?;
        stream.read_exact(&mut data)?;
        let ms = start.elapsed().as_secs_f64() * 1000.;
        if data[..] != expected {
            return Err(io::Error::other("bad gateway response"));
        }
        times.push(ms)
    }
    times.sort_by(f64::total_cmp);
    let mean = times.iter().sum::<f64>() / count as f64;
    let sd = (times.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / count as f64).sqrt();
    let med = (times[(count - 1) / 2] + times[count / 2]) / 2.;
    println!(
        "gateway {count} PASS ms min={:.4} median={med:.4} mean={mean:.4} max={:.4} sd={sd:.4}",
        times[0],
        times[count - 1]
    );
    Ok(())
}
fn main() -> io::Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    if args.len() != 3 {
        return Err(io::Error::other(
            "expected local ports: Monitor Actuator Gateway",
        ));
    }
    let mut m = connect(&args[0])?;
    let mut a = connect(&args[1])?;
    let mut g = connect(&args[2])?;
    g.set_read_timeout(Some(Duration::from_secs(10)))?;
    let mut readers = vec![];
    let start = std::sync::Arc::new(std::sync::Barrier::new(3));
    for (mut input, output, id) in [
        (m.try_clone()?, a.try_clone()?, 0),
        (a.try_clone()?, m.try_clone()?, 1),
    ] {
        input.set_read_timeout(Some(Duration::from_secs(10)))?;
        let mut first = [0; 8];
        input.read_exact(&mut first)?;
        let range = match env::var("TINKERTOY_BOARD").as_deref() {
            Ok("ia32") => 0x100000..=0x1ffffff,
            Ok("zephyr") => 0x20000000..=0x2000ffff,
            _ => 0x20000000..=0x20001c00,
        };
        if !matches!(decode(first),Some((kind,sp)) if kind==id && range.contains(&sp)) {
            return Err(io::Error::other("startup frame"));
        }
        input.set_read_timeout(Some(Duration::from_millis(200)))?;
        let gate = start.clone();
        readers.push(thread::spawn(move || {
            gate.wait();
            relay(input, output, id)
        }));
    }
    println!("ready");
    start.wait();
    for line in io::stdin().lock().lines() {
        if readers.iter().any(|t| t.is_finished()) {
            return Err(io::Error::other("device disconnected"));
        }
        let line = line?;
        let words: Vec<_> = line.split_whitespace().collect();
        match words.as_slice() {
            ["soil", n] if n.parse::<u32>().is_ok_and(|v| v <= 100) => {
                m.write_all(&message(MOISTURE, n.parse().unwrap()))?
            }
            ["water", n @ ("0" | "1")] => a.write_all(&message(WATER, n.parse().unwrap()))?,
            ["dry"] => a.write_all(&message(DRY, 0))?,
            ["wet"] => a.write_all(&message(WET, 0))?,
            ["coap"] => benchmark(&mut g, 1, 0)?,
            ["gateway", n, d]
                if matches!(n.parse::<usize>(), Ok(1..=1000000))
                    && matches!(d.parse::<u64>(), Ok(0..=60000)) =>
            {
                benchmark(&mut g, n.parse().unwrap(), d.parse().unwrap())?
            }
            ["exit"] => break,
            _ => eprintln!(
                "soil 0..100 | water 0/1 | dry | wet | coap | gateway trials delay_ms | exit"
            ),
        }
    }
    STOP.store(true, Ordering::Release);
    for t in readers {
        t.join()
            .map_err(|_| io::Error::other("relay thread panicked"))??;
    }
    Ok(())
}
