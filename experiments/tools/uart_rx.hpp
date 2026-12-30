// Included only by the patched Monitor and Actuator dispatcher copies.
// A single UART1 IRQ owns this state. A pending IRQ can outlive its bytes.
#pragma once

static inline bool readMessage(Message& message)
{
    static_assert(sizeof(Message) == 8);
    static Message partial{};
    static unsigned filled = 0;
    auto bytes = reinterpret_cast<unsigned char*>(&partial);
    while (!PL011::isRecvEmpty(PL011::kUART1)) {
        bytes[filled++] = PL011::readRegister16(PL011::kUART1, PL011::Registers::rDATA);
        if (filled == sizeof(Message)) {
            message = partial;
            filled = 0;
            // Return one message per dispatch. Reading DR drops the RX level
            // when empty. Do not clear the next frame's interrupt via ICR.
            return true;
        }
    }
    return false;
}
