//! Return source positions, never edit the checked-out source.
use syn::{
    visit::{self, Visit},
    Block, Signature,
};
struct Sites;
fn site(sig: &Signature, block: &Block) {
    let start = block.brace_token.span.open().start();
    let kind = if sig.constness.is_some() {
        "const"
    } else {
        "body"
    };
    println!("{} {} {} {}", start.line, start.column, kind, sig.ident);
}
impl<'ast> Visit<'ast> for Sites {
    fn visit_item_fn(&mut self, n: &'ast syn::ItemFn) {
        site(&n.sig, &n.block);
        visit::visit_item_fn(self, n);
    }
    fn visit_impl_item_fn(&mut self, n: &'ast syn::ImplItemFn) {
        site(&n.sig, &n.block);
        visit::visit_impl_item_fn(self, n);
    }
    fn visit_trait_item_fn(&mut self, n: &'ast syn::TraitItemFn) {
        if let Some(b) = &n.default {
            site(&n.sig, b);
        }
        visit::visit_trait_item_fn(self, n);
    }
}
fn main() {
    for p in std::env::args().skip(1) {
        println!("@{p}");
        let f = syn::parse_file(&std::fs::read_to_string(p).unwrap()).unwrap();
        Sites.visit_file(&f);
    }
}
