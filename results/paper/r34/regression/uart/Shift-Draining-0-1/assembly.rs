type Link = tinkertoy_rs::interaction::Endpoint<
    tinkertoy_rs::transfer::Draining,
    tinkertoy_rs::request::Shift<tinkertoy_rs::interaction::Message>,
    false, 1>;
