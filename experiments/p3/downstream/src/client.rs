//! Fixed application: no provider, table, or machine type.
use tt_modules::services::Call;

pub fn sample(port: &mut impl Call<32>) -> u32 {
    port.call(0x1234)
}
