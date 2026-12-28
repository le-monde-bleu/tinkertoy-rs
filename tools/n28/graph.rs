//! Use the production graph traversal with the N28 experimental registry.
#![forbid(unsafe_code)]
#[path="../../host/contract-check/src/graph.rs"]
mod graph;
use std::collections::BTreeSet;
use std::io::{self,Read};
fn main(){
 let mut registry=String::new();
 io::stdin().read_to_string(&mut registry).unwrap();
 let mut rows=registry.lines();
 let roots:BTreeSet<_>=rows.next().unwrap().split_whitespace().collect();
 let mut graph=graph::Graph::new();
 for line in rows{
  let mut cols=line.split_whitespace();
  assert!(graph.insert(cols.next().unwrap(),cols.collect()).is_none());
 }
 for k in graph.keys(){
  let leaves=graph::leaves(k,&graph,&roots);
  println!("{} {}",k,leaves.into_iter().collect::<Vec<_>>().join(" "));
 }
}
