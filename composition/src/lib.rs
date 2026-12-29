//! Compile-time declarations for system recipes. Runtime mechanisms live in tt-modules.
#![no_std]
#![forbid(unsafe_code)]

#[cfg(feature = "machine")]
pub mod machine;

// Re-export the original paths for existing recipes and hygienic macro expansion.
pub use tt_modules::{
    dispatcher as dispatch,
    dispatcher::{Binding, Recipe, Scalar, Table, FIRST_SERVICE},
    syscall::Client,
};
pub mod typed {
    pub use tt_modules::{
        services::typed::serve,
        syscall::{Invoke, Operation, Provides},
    };
}

/// Direct dispatch has no table. One declaration fixes the wire numbers
/// and gives the receiver a closed key for exhaustive matching.
#[macro_export]
macro_rules! service_ids {
    ($vis:vis enum $name:ident { $($op:ident = $id:literal),+ $(,)? }) => {
        #[repr(u8)]
        $vis enum $name { $($op = $id),+ }
        const _: () = { $(::core::assert!($name::$op as u8 >= $crate::FIRST_SERVICE, "reserved service");)+ };
        impl ::core::convert::TryFrom<u8> for $name {
            type Error = ();
            fn try_from(id: u8) -> ::core::result::Result<Self, ()> {
                use ::core::result::Result::{Ok, Err};
                match id { $($id => Ok(Self::$op),)+ _ => Err(()) }
            }
        }
    };
}

/// Bind each operation and handler once. Optional raw entries share ID checks
/// and the same table, but never grant an Invoke capability.
#[macro_export]
macro_rules! typed_routes {
    ($recipe:ty, $state:ty { $($op:ty => $run:path),+ $(,)? } $(, raw { $($id:expr => $raw:path),+ $(,)? })?) => {
        $(impl $crate::typed::Provides<$crate::dispatch::Routine<$state>, $op> for $recipe {})+
        impl $crate::Recipe<$crate::dispatch::Routine<$state>> for $recipe {
            const TABLE: $crate::Table<$crate::dispatch::Routine<$state>> =
              $crate::Table::new(&[$(
                $crate::Binding::route(<$op as $crate::typed::Operation>::ID,
                    |state,r| $crate::typed::serve::<$state,$op>(state,r.caller,r.value,$run)),
              )+ $($($crate::Binding::route($id, $raw),)+)?]);
        }
    };
}

/// Generate distinct event entries. Normal return runs the supplied diverging
/// completion function. Registration, priorities and re-binding stay explicit.
#[macro_export]
macro_rules! handlers {
    ($finish:path; $($name:ident => $body:expr;)+) => {$(
        extern "C" fn $name() -> ! {
            let (): () = $body;
            $finish()
        }
    )+};
}
