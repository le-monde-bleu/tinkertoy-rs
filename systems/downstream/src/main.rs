#![no_std]
#![no_main]
#![deny(unsafe_op_in_unsafe_fn)]
#[path = "../../common/assembly.rs"]
mod assembly;
#[path = "../../common/jobs.rs"]
mod jobs;
mod system;
use jobs::pipeline;
#[cfg(target_arch = "x86")]
#[path = "../../../platforms/ia32/app_pipeline.rs"]
mod app;
#[cfg(target_arch = "arm")]
mod arm;
#[cfg(target_arch = "x86")]
#[path = "../../../platforms/ia32/machine.rs"]
#[allow(dead_code)]
mod machine;
#[cfg(target_arch = "x86")]
use machine::*;
