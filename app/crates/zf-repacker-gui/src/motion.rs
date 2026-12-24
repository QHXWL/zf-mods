use eframe::egui::{self, Id};

fn reduce_motion_key() -> Id {
    Id::new("zf_stringers_reduce_motion")
}

pub fn reduce_motion_enabled(ctx: &egui::Context) -> bool {
    ctx.data(|d| d.get_temp::<bool>(reduce_motion_key()).unwrap_or(false))
}

pub fn set_reduce_motion(ctx: &egui::Context, enabled: bool) {
    ctx.data_mut(|d| d.insert_temp(reduce_motion_key(), enabled));
}

/// Angular frequency (rad/s) and damping ratio from the Stringers sources in MOTION_MAP.md.
#[derive(Clone, Copy, Debug)]
pub struct Spring(f32, f32);

impl Spring {
    const fn response(seconds: f32, ratio: f32) -> Self {
        Self(std::f32::consts::TAU / seconds, ratio)
    }
}

pub const TOUCH: Spring = Spring::response(0.215, 0.80);
pub const PRESS: Spring = Spring::response(0.235, 0.78);
pub const SELECT: Spring = Spring(19.5, 0.81);
pub const CARD: Spring = Spring(18.5, 0.76);
pub const SHEET: Spring = Spring::response(0.38, 0.86);
pub const TOAST: Spring = Spring(22., 0.77);
pub const NUMBER: Spring = Spring(21., 0.73);
pub const METER: Spring = Spring::response(0.30, 0.94);
pub const HOLD: Spring = Spring(34., 0.63);

#[derive(Clone, Copy, Debug)]
struct Axis {
    x: f32,
    v: f32,
    target: f32,
    time: f64,
}

impl Axis {
    fn at(target: f32, time: f64) -> Self {
        Self {
            x: target,
            v: 0.,
            target,
            time,
        }
    }

    fn advance(self, now: f64, target: f32, spring: Spring) -> Self {
        // Account for the elapsed interval under the OLD goal. A click after a
        // long idle and a second layout pass both begin with zero elapsed time.
        let (x, v) = step_spring_closed_form(
            self.x,
            self.v,
            self.target,
            (now - self.time).max(0.) as f32,
            spring.0,
            spring.1,
        );
        // Stop at the detent. This also keeps a measured fill from leading its sample.
        if (self.target - self.x) * (self.target - x) <= 0.
            || ((x - self.target).abs() < 0.0002 && v.abs() < 0.005)
        {
            Self {
                target,
                ..Self::at(self.target, now)
            }
        } else {
            Self {
                x,
                v,
                target,
                time: now,
            }
        }
    }
}

/// Exact closed-form integration step for `x'' + 2 * damping * omega * x' + omega^2 * (x - target) = 0`.
/// Preserves both displacement and velocity across mid-flight target changes.
pub fn step_spring_closed_form(
    x: f32,
    v: f32,
    target: f32,
    dt: f32,
    omega: f32,
    damping: f32,
) -> (f32, f32) {
    if dt <= 0.0 || omega <= 0.0 {
        return (x, v);
    }
    let z = damping.clamp(0.05, 0.999);
    let a = z * omega;
    if a * dt > 18.0 {
        return (target, 0.0);
    }
    let b = omega * (1.0 - z * z).sqrt();
    let offset = x - target;
    let decay = (-a * dt).exp();
    let c = (b * dt).cos();
    let s = (b * dt).sin() / b;

    let next_x = target + decay * (offset * c + (v + a * offset) * s);
    let next_v = decay * (v * c - (a * v + omega * omega * offset) * s);
    (next_x, next_v)
}

/// Presentation only. The same solver drives normalized ink and measured extents in points.
pub fn follow(ctx: &egui::Context, id: Id, target: f32, spring: Spring) -> f32 {
    let now = ctx.input(|i| i.time);
    let x = ctx.data_mut(|d| {
        let instant = d.get_temp::<bool>(reduce_motion_key()).unwrap_or(false);
        let state = d.get_temp_mut_or_insert_with(id, || Axis::at(target, now));
        if instant {
            *state = Axis::at(target, now);
        } else if state.target != target || state.x != target || state.v != 0. {
            *state = state.advance(now, target, spring);
        }
        state.x
    });
    if x != target {
        ctx.request_repaint();
    }
    x
}

pub fn switch(ctx: &egui::Context, id: Id, on: bool, spring: Spring) -> f32 {
    follow(ctx, id, if on { 1. } else { 0. }, spring)
}

/// Restart a paint-only reveal on content change or popup re-entry.
pub fn arrival(ui: &egui::Ui, key: Id, spring: Spring) -> f32 {
    let ctx = ui.ctx();
    let now = ctx.input(|i| i.time);
    let pass = ctx.cumulative_pass_nr();
    let instant = reduce_motion_enabled(ctx);
    let x = ctx.data_mut(|d| {
        let state = d.get_temp_mut_or_insert_with(key, || (pass, Axis::at(0., now)));
        if pass > state.0 + 1 {
            state.1 = Axis::at(0., now);
        }
        state.0 = pass;
        state.1 = if instant {
            Axis::at(1., now)
        } else {
            Axis {
                target: 1.,
                ..state.1
            }
            .advance(now, 1., spring)
        };
        state.1.x
    });
    if x < 1. {
        ctx.request_repaint();
    }
    x
}

/// Lay out all rows at their final width. Only the clip edge and reserved extent move.
pub fn reveal(
    ui: &mut egui::Ui,
    id: Id,
    open: bool,
    spring: Spring,
    body: impl FnOnce(&mut egui::Ui),
) {
    let t = switch(ui.ctx(), id, open, spring);
    let mut child = ui.new_child(egui::UiBuilder::new().id_salt(id));
    if t <= 0. && !open {
        return;
    }
    let height = ui.ctx().data(|d| d.get_temp::<f32>(id)).unwrap_or(0.);
    if t < 1. {
        let mut clip = child.clip_rect();
        clip.min.y = clip.min.y.max(child.cursor().top());
        clip.max.y = clip.max.y.min(child.cursor().top() + height * t);
        child.set_clip_rect(clip);
        child.multiply_opacity(t);
        if t == 0. {
            child.disable();
        }
    }
    body(&mut child);
    let full = child.min_rect().height();
    if full != height {
        ui.ctx().data_mut(|d| d.insert_temp(id, full));
    }
    ui.add_space((full + ui.spacing().item_spacing.y) * t);
}

/// Keep the following slot attached to changing, localized description text.
pub fn slot_details(ui: &mut egui::Ui, body: impl FnOnce(&mut egui::Ui)) {
    let id = ui.id().with("slot_details");
    let mut child = ui.new_child(egui::UiBuilder::new().id_salt(id));
    let last_height = ui.ctx().data(|d| d.get_temp::<f32>(id));
    if let Some(height) = last_height {
        let mut clip = child.clip_rect();
        clip.max.y = clip.max.y.min(child.cursor().top() + height);
        child.set_clip_rect(clip);
    }
    body(&mut child);
    let height = follow(ui.ctx(), id, child.min_rect().height(), CARD);
    if last_height != Some(height) {
        ui.ctx().data_mut(|d| d.insert_temp(id, height));
        ui.ctx().request_repaint();
    }
    ui.add_space(height);
}

// =============================================================================
// Viscous Hold-to-Confirm Safety Button (`hold-to-confirm-fill-button`)
// =============================================================================

#[derive(Debug, Clone, Copy, Default)]
struct HoldButtonState {
    started: Option<f64>,
    fired: bool,
    last_pass: u64,
}

#[derive(Debug, Clone, Copy)]
pub struct HoldButtonSample {
    pub fill: f32,
    pub fired_this_frame: bool,
}

/// Require a single uninterrupted press even when animation is disabled.
/// Dropping a frame of UI (e.g. navigating away) cancels the pending hold.
pub fn sample_hold_to_confirm(ctx: &egui::Context, id: Id, is_held: bool) -> HoldButtonSample {
    let now = ctx.input(|i| i.time);
    let pass = ctx.cumulative_pass_nr();
    let sample = ctx.data_mut(|data| {
        let state = data.get_temp_mut_or_default::<HoldButtonState>(id);
        if !is_held || pass > state.last_pass + 1 {
            *state = HoldButtonState::default();
        }
        state.last_pass = pass;
        let fill = if is_held {
            ((now - *state.started.get_or_insert(now)) / 0.9).clamp(0., 1.) as f32
        } else {
            0.
        };
        let fired_this_frame = fill >= 1. && !state.fired;
        state.fired |= fired_this_frame;
        HoldButtonSample {
            fill,
            fired_this_frame,
        }
    });
    if is_held && sample.fill < 1. {
        ctx.request_repaint();
    }
    sample
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reduced_motion_snaps_to_target_and_resumes_from_rest() {
        let ctx = egui::Context::default();
        let id = Id::new("drawer");
        let _ = ctx.run(Default::default(), |ctx| {
            set_reduce_motion(ctx, true);
            assert_eq!(follow(ctx, id, 1., SHEET), 1.);
            assert_eq!(follow(ctx, id, 0., SHEET), 0.);
            set_reduce_motion(ctx, false);
            assert_eq!(follow(ctx, id, 0., SHEET), 0.);
        });
    }

    #[test]
    fn hold_requires_one_continuous_press_even_with_reduced_motion() {
        for reduce in [false, true] {
            let ctx = egui::Context::default();
            set_reduce_motion(&ctx, reduce);
            let mut fired = Vec::new();
            for (time, held) in [
                (0., true),
                (0.8, false),
                (0.85, true),
                (1., true),
                (1.8, true),
                (2., true),
            ] {
                let _ = ctx.run(
                    egui::RawInput {
                        time: Some(time),
                        ..Default::default()
                    },
                    |ctx| {
                        if sample_hold_to_confirm(ctx, Id::new("test"), held).fired_this_frame {
                            fired.push(time);
                        }
                    },
                );
            }
            assert_eq!(fired, [1.8]);
        }
    }

    #[test]
    fn closed_form_spring_converges_and_preserves_momentum() {
        let mut x = 0.0_f32;
        let mut v = 0.0_f32;
        for _ in 0..90 {
            let (nx, nv) = step_spring_closed_form(x, v, 10.0, 1.0 / 60.0, 22.0, 0.78);
            x = nx;
            v = nv;
        }
        assert!(
            (x - 10.0).abs() < 0.01,
            "expected convergence to 10.0, got {x}"
        );
        assert!(v.abs() < 0.05, "expected settled velocity, got {v}");

        // Mid-flight target reversal preserves continuous velocity
        let (x1, v1) = step_spring_closed_form(0.0, 0.0, 100.0, 0.03, 20.0, 0.75);
        assert!(v1 > 0.0);
        let (x2, _v2) = step_spring_closed_form(x1, v1, 0.0, 1.0 / 120.0, 20.0, 0.75);
        // Due to positive momentum v1, x2 does not teleport backward instantaneously
        assert!((x2 - x1).abs() < 10.0);
    }

    #[test]
    fn identical_elapsed_time_at_60_120_and_240_hz() {
        for curve in [
            TOUCH, PRESS, SELECT, CARD, SHEET, TOAST, NUMBER, METER, HOLD,
        ] {
            let sample = |hz: u32| {
                let mut state = Axis::at(0., 0.).advance(42., 1., curve);
                assert_eq!((state.x, state.v), (0., 0.));
                for frame in 1..=hz / 10 {
                    state = state.advance(42. + frame as f64 / hz as f64, 1., curve);
                }
                state
            };
            let reference = sample(60);
            for hz in [120, 240] {
                let a = sample(hz);
                assert!((reference.x - a.x).abs() < 0.00001);
                assert!((reference.v - a.v).abs() < 0.0001);
                let b = a.advance(a.time, 0., curve);
                assert_eq!((a.x, a.v), (b.x, b.v));
                assert_eq!(b.advance(a.time + 5., 0., curve).x, 0.);
            }
        }
    }

    #[test]
    fn detents_never_bounce_or_overstate_measurements() {
        for curve in [
            TOUCH, PRESS, SELECT, CARD, SHEET, TOAST, NUMBER, METER, HOLD,
        ] {
            let mut a = Axis::at(0., 0.);
            for goal in [0.31, 0.8, 1., 0.] {
                a = a.advance(a.time, goal, curve);
                for _ in 0..120 {
                    let b = a.advance(a.time + 1. / 120., goal, curve);
                    assert!((goal.min(a.x)..=goal.max(a.x)).contains(&b.x));
                    a = b;
                }
                assert_eq!((a.x, a.v), (goal, 0.));
            }
        }
    }

    #[test]
    fn missing_a_pass_cancels_hold_even_if_pointer_is_still_down() {
        let ctx = egui::Context::default();
        for (time, visible) in [(0., true), (0.45, false), (1., true)] {
            let _ = ctx.run(
                egui::RawInput {
                    time: Some(time),
                    ..Default::default()
                },
                |ctx| {
                    if visible {
                        let sample = sample_hold_to_confirm(ctx, Id::new("drive"), true);
                        assert_eq!(sample.fill, 0.);
                        assert!(!sample.fired_this_frame);
                    }
                },
            );
        }
    }
}
