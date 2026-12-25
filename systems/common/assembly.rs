//! Static binding contract shared by event and job images. No string registry.
#![forbid(unsafe_code)]
pub trait Assemble {
    type Product;
    fn assemble() -> Self::Product;
}

pub fn assemble<S: Assemble>() -> S::Product {
    S::assemble()
}
