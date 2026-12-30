// SPDX-License-Identifier: MIT
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { Renderer, render, wav } from "./audio.mjs";
import { observer, pitchColour, trace } from "./motion.mjs";
import { noiseBands, populate } from "./noise.mjs";
import { envelope, phase, prepare, sweepAt } from "./perform.mjs";
import { excursion, frequency, intensity, phrasing } from "./phrasing.mjs";
import { response } from "./response.mjs";

function load(slug) {
	const tmp = mkdtempSync(join(tmpdir(), "instrument-"));
	try {
		const path = join(tmp, "program.json");
		const root =
			process.env.SOUND_COMMONS_ROOT ??
			fileURLToPath(new URL("../../../", import.meta.url));
		execFileSync(process.env.PYTHON ?? "python", [
			"-m",
			"hyperobjects_sound.cli",
			"program",
			join(root, slug, "sound.graph.json"),
			"--out",
			path,
		]);
		return JSON.parse(readFileSync(path, "utf8"));
	} finally {
		rmSync(tmp, { recursive: true });
	}
}

const program = load("classical-guitar");
const pluck = (options = {}, i = 100) =>
	prepare(program, i, { seconds: 0.342, seed: 2103, ...options });
const maximum = (arr) => arr.reduce((n, x) => Math.max(n, Math.abs(x)), 0);
const diff = (a, b) => maximum(a.map((x, i) => x - b[i]));

test("a fretted contact changes the active span, resonance and stereo pressure", () => {
	const a = pluck({}, 100),
		b = pluck({}, 112);
	assert.equal(a.port.label.en.split(" ")[0], "E2");
	assert.ok(Math.abs(b.f0 / a.f0 - 2) < 0.07);
	const open = observer(a)(0.04).span[0],
		stopped = observer(b)(0.04).span[0];
	assert.ok(Math.abs(stopped.mm / open.mm - 0.5) < 0.01);
	assert.equal(open.kind, "wire");
	assert.equal(open.points[0], 0);
	assert.equal(open.points.at(-1), 0);
	const [left, right] = render(a);
	assert.ok(diff(left, right) > 0.00001);
	assert.ok(diff(left, render(b)[0]) > 0.01);
});

test("release, gesture, contact, calibration and bridge admittance change the result", () => {
	const baseline = render(pluck())[0];
	for (const options of [
		{ velocity: 0.24 },
		{ contact: 0.23 },
		{ hardness: 0.92 },
		{ calibration: 0 },
		{ gate: 0.04 },
		{ sympathy: 0 },
	]) {
		const y = render(pluck(options))[0];
		assert.ok(diff(y, baseline) > 0.000001, JSON.stringify(options));
	}
	const changed = structuredClone(program);
	for (const m of changed.instrument.radiation) m[0] *= 1.12;
	const y = render(prepare(changed, 100, { seconds: 0.342, seed: 2103 }))[0];
	assert.ok(diff(y, baseline) > 0.0001);
	const silent = render(pluck({ velocity: 0 }));
	assert.ok(silent.every((ch) => ch.every((x) => x === 0)));
	const stopped = render(pluck({ gate: 0.02, release: 0.046 }))[0];
	assert.equal(maximum(stopped.subarray(48000 * 0.14)), 0);
});

test("whole and streamed renders are sample-identical at arbitrary boundaries", () => {
	for (const rate of [
		44100, 48000, 48001, 88200, 96000, 176400, 191999, 192000,
	]) {
		const voice = pluck({ rate });
		const reference = render(voice);
		const { fit, ...transport } = voice;
		assert.ok(fit);
		const r = new Renderer(structuredClone(transport));
		let previous = 0;
		for (const n of [1, 127, 257, 222, 4096, 0, 2, 371, 111, 72000]) {
			const out = r.read(n);
			for (let i = 0; i < out.length; i++)
				assert.deepEqual(out[i], reference[i].slice(previous, previous + n));
			previous += out[0].length;
		}
		assert.equal(r.remaining, 0);
		assert.equal(r.read(2)[0].length, 0);
		assert.throws(() => r.read(-1));
		assert.ok(
			reference.every((ch) => maximum(ch) < 1 && ch.every(Number.isFinite)),
		);
	}
});

test("wire and spatial soundboard survive forward and reverse seeks on the same sample clock", () => {
	const v = pluck({ live: true });
	const see = observer(v);
	const t = 1159 / v.c.rate;
	const attack = structuredClone(see(t));
	assert.equal(attack.frame, 1159);
	const { surface, points } = attack.board;
	assert.equal(points.length, surface.solid.length);
	assert.ok(maximum(points) > 0);
	assert.ok(points.every((x, j) => surface.solid[j] || x === 0));
	const later = see(t + 0.0005);
	assert.ok(diff(attack.span[0].points, later.span[0].points) > 0.00001);
	assert.ok(diff(points, later.board.points) > 0.00001);
	const after = see(v.c.seconds + 0.5);
	assert.equal(after.energy, 0);
	assert.equal(maximum(after.board.points), 0);
	assert.deepEqual(see(t), attack);
});

test("pressure trace preserves peaks and identifies uncaptured intervals", () => {
	const a = Float32Array.of(0, 0, -0.25, 1, 0, 0, 0.25, 0, 0);
	const b = trace(a, 4, 8, 3);
	assert.equal(b.count, 9);
	assert.equal(b.peak, 1);
	assert.equal(b.low[0], -0.25);
	assert.equal(b.high[0], 1);
	assert.ok(Math.abs(b.rms - Math.sqrt(1.125 / 9)) < 1e-10);
	const start = trace(a, 0, 4, 5);
	assert.deepEqual([...start.valid], [0, 0, 1, 1, 1]);
	assert.equal(start.peak, 0.25);
	assert.equal(Math.max(...start.high), 0);
	assert.equal(start.high.at(-1), -0.25);
	assert.throws(() => trace(a, 0, 1, 1));
	assert.throws(() => trace(a, 0, Number.NaN));
});

test("pitch hue wraps at the octave and reports tuning offsets separately", () => {
	assert.equal(pitchColour(440).hue, pitchColour(880).hue);
	assert.equal(pitchColour(440).note, 69);
	assert.ok(
		Math.abs(pitchColour(440 * 2 ** (0.25 / 12)).deviation - 25) < 0.00001,
	);
	assert.throws(() => pitchColour(0));
});

test("24-bit stereo PCM has exact chunk lengths, signed endpoints and bounded dither", () => {
	const v = pluck();
	const channels = render(v);
	const data = wav(channels, v.c.rate);
	const file = Buffer.from(data);
	assert.equal(file.toString("ascii", 0, 4), "RIFF");
	assert.equal(file.readUInt32LE(24), 48000);
	assert.equal(file.readUInt16LE(34), 24);
	assert.equal(file.readUInt32LE(40), 6 * v.c.frames);
	assert.equal(file.length, 44 + 6 * v.c.frames);
	for (let i = 0; i < v.c.frames; i++)
		for (let k = 0; k < 2; k++) {
			const x = file.readIntLE(44 + 6 * i + 3 * k, 3) / 8388608;
			assert.ok(Math.abs(x - channels[k][i]) < 1.51 / 8388608);
		}
	const edge = Buffer.from(wav([[-2, 0, 2]], 48000));
	assert.equal(edge.readIntLE(44, 3), -8388608);
	assert.equal(edge.readIntLE(47, 3), 0);
	assert.equal(edge.readIntLE(50, 3), 8388607);
	assert.throws(() => wav([[Infinity]], 48000));
});

test("reject invalid requests before allocating", () => {
	for (const bad of [
		{ rate: 8000 },
		{ seconds: 1000 },
		{ velocity: -1 },
		{ cents: 1201 },
		{ contact: Infinity },
	]) {
		assert.throws(() => pluck(bad));
	}
	assert.throws(() => pluck({}, 120));
});

test("sustained modes share the same repeatable pitch trajectory", () => {
	const net = { origin: { slug: "violin" }, family: "bowed" };
	const settings = {
		expression: 0.72,
		vibrato: 18,
		speed: 5.4,
		seed: 101,
		sustain: true,
		seconds: 2,
	};
	const p = phrasing(net, settings);
	const c = { ...settings, phase: null, phrase: p };
	const m = { hz: 440, harmonic: 1, delay: 0, vibrato: 1 };
	assert.deepEqual(p, phrasing(net, settings));
	assert.equal(phrasing(net, { ...settings, expression: 0, vibrato: 0 }), null);
	assert.notDeepEqual(p, phrasing(net, { ...settings, seed: 212 }));
	const h = 0.0000005;
	for (const t of [0.0053, 0.359, 0.6612, 1.93371]) {
		const f = frequency(m, t, c);
		const measured =
			440 * (1 + (excursion(p, t + h) - excursion(p, t - h)) / (2 * h));
		assert.ok(Math.abs(f - measured) < 0.0001);
		assert.equal(f * 2, frequency({ ...m, hz: 880, harmonic: 2 }, t, c));
		assert.ok(intensity(m, t, c) > 0);
		assert.ok(Math.abs(f / 440 - 1) <= 0.03);
	}
});

test("a swept antenna follows distance, resolves the mixer and can seek in either direction", () => {
	const data = load("theremin");
	const sweep = { to: 45, ms: 1000 };
	const v = prepare(data, 33, { sweep, seconds: 2 });
	const at = observer(v);
	const rows = v.net.systems;
	const fixed = prepare(data, 33, { seconds: 2 });
	assert.equal(sweepAt(fixed, 0.6), null);
	assert.equal(at(0).sweep.hz, 440);
	const mid = structuredClone(at(0.5));
	// The moving sphere and 77-segment rod solve gives 605.459 Hz here.
	assert.ok(Math.abs(mid.sweep.distanceMm - 104.322204) < 1e-5);
	assert.ok(Math.abs(mid.sweep.hz - 605.45925) < 0.001);
	assert.equal(mid.frame, 24000);
	assert.equal(mid.sweep.to, 45);
	assert.ok(Math.abs(at(1).sweep.hz - 880) < 1e-5);
	assert.deepEqual(at(1.45).sweep, at(1).sweep);
	assert.equal(v.waves.length, 6);
	for (const [i, w] of v.waves.entries()) {
		assert.deepEqual(mid.colours[i], pitchColour(mid.sweep.hz * w.harmonic));
		assert.ok(
			Math.abs(frequency(w, 0.5, v.c) - mid.sweep.hz * w.harmonic) < 1e-5,
		);
		const next = rows[45].modes[w.path];
		const base = rows[33].modes[w.path];
		assert.ok(Math.abs(intensity(w, 1, v.c) - next[2] / base[2]) < 1e-8);
		const pure = 2 * Math.PI * w.hz * (1 + excursion(v.c.phrase, 1));
		assert.ok(
			Math.abs(phase(w, 1, v.c) - w.phase - pure - (next[6] - base[6])) < 1e-8,
		);
	}
	assert.deepEqual(at(0.5), mid);
	const down = prepare(data, 45, { sweep: { to: 33, ms: 1000 } });
	for (const t of [0, 0.09, 0.571125, 0.9, 1]) {
		const a = sweepAt(v, t),
			b = sweepAt(down, 1 - t);
		assert.ok(Math.abs(a.distanceMm - b.distanceMm) < 1e-9);
		assert.ok(Math.abs(a.hz - b.hz) < 1e-7);
	}
	const raised = prepare(data, 33, { sweep, cents: 1200 });
	assert.equal(sweepAt(raised, 0.5).hz, mid.sweep.hz * 2);
	assert.throws(() => pluck({ sweep }), RangeError);
	for (const overrides of [
		{ to: 33 },
		{ to: -1 },
		{ to: 61 },
		{ to: 1.5 },
		{ ms: 99 },
		{ ms: 2401 },
		{ ms: 500.2 },
		{ ms: "500" },
	])
		assert.throws(
			() => prepare(data, 33, { sweep: { ...sweep, ...overrides } }),
			RangeError,
		);
	assert.throws(
		() => prepare(data, 33, { sweep, technique: "pizzicato" }),
		RangeError,
	);
	const broken = structuredClone(data);
	broken.instrument.systems[1].attributes.gradient_hz_mm = 0;
	assert.throws(() => prepare(broken, 33, { sweep }), RangeError);
});

test("full-range theremin sweeps stream the same samples as a fresh take at all three export rates", () => {
	const data = load("theremin");
	for (const [from, to, ms] of [
		[0, 60, 100],
		[60, 0, 2400],
	]) {
		for (const rate of [48000, 96000, 192000]) {
			const settings = { rate, sweep: { to, ms }, seconds: ms / 1000 + 0.1 };
			const v = prepare(data, from, settings);
			const reference = render(v);
			assert.ok(maximum(reference[0]) > 0.01);
			assert.ok(
				reference.every((ch) => ch.every(Number.isFinite) && maximum(ch) < 1),
			);
			const streaming = new Renderer(
				structuredClone(prepare(data, from, settings)),
			);
			let offset = 0;
			for (const n of [
				7,
				134,
				Math.floor((rate * ms) / 1000) - 142,
				2,
				401,
				rate,
			]) {
				const block = streaming.read(n);
				for (let i = 0; i < block.length; i++)
					assert.deepEqual(block[i], reference[i].slice(offset, offset + n));
				offset += block[0].length;
			}
			assert.equal(streaming.remaining, 0);
			const held = sweepAt(v, v.c.seconds);
			assert.ok(Math.abs(held.hz - v.net.systems[to].hz) < 1e-5);
		}
	}
	const short = prepare(data, 0, { seconds: 0.2, sweep: { to: 60, ms: 2400 } });
	assert.equal(sweepAt(short, 3).progress, sweepAt(short, 0.2).progress);
	assert.ok(sweepAt(short, 3).progress < 1);
});

test("air rise preserves the original strike and moves both sound and bore pressure", () => {
	const pipes = load("pan-flute");
	const cfg = { seconds: 0.7, rate: 48000, seed: 512 };
	const natural = prepare(pipes, 0, cfg);
	const zero = prepare(pipes, 0, { ...cfg, airRiseMs: 0 });
	const soft = prepare(pipes, 0, { ...cfg, airRiseMs: 400 });
	assert.equal(soft.f0, natural.f0);
	assert.deepEqual(soft.ids, natural.ids);
	const a = render(natural),
		b = render(soft);
	assert.deepEqual(render(zero), a);
	for (const ch of [0, 1]) {
		assert.ok(
			maximum(b[ch].subarray(0, 960)) < maximum(a[ch].subarray(0, 960)) * 0.2,
		);
		assert.ok(maximum(b[ch].subarray(24000)) > 1e-5);
	}
	const at = observer(soft),
		original = observer(natural);
	const t = 0.2;
	const motion = structuredClone(at(t));
	const basis = original(t);
	assert.equal(motion.span[0].quantity, "pressure");
	const q = basis.span[0].points;
	assert.ok(maximum(q) > 1e-5);
	assert.ok(
		diff(
			motion.span[0].points,
			q.map((x) => x * 0.5),
		) < 1e-5,
	);
	at(0.51);
	assert.deepEqual(at(t), motion);
	const output = new Renderer(soft);
	for (let offset = 0; output.remaining; ) {
		const block = output.read(677);
		for (const ch of [0, 1])
			assert.deepEqual(
				block[ch],
				b[ch].subarray(offset, offset + block[ch].length),
			);
		offset += block[0].length;
	}
	assert.throws(() => pluck({ airRiseMs: 50 }), /wind/);
	for (const airRiseMs of [-1, Infinity, "10", NaN, 2001]) {
		assert.throws(() => prepare(pipes, 0, { ...cfg, airRiseMs }), /airRiseMs/);
	}
});

test("bellows drive both ranks and stop building after an early release", () => {
	const organ = load("reed-organ");
	const cfg = {
		seconds: 0.54,
		gate: 0.086,
		release: 0.085,
		rate: 44100,
		seed: 55,
	};
	const natural = prepare(organ, 12, cfg);
	const swell = prepare(organ, 12, { ...cfg, airRiseMs: 1400 });
	assert.equal(swell.ids.length, 2);
	for (const id of swell.ids) {
		const mode = swell.waves.find((w) => w.source === id && w.harmonic === 1);
		assert.ok(mode);
		const pressure = (t) =>
			Math.expm1((-4 * Math.min(t, cfg.gate)) / 1.4) / Math.expm1(-4);
		for (const t of [0.02, 0.04, 0.086, 0.17]) {
			const ratio = envelope(mode, t, swell) / envelope(mode, t, natural);
			assert.ok(Math.abs(ratio - pressure(t)) < 1e-10);
		}
	}
	const a = render(swell);
	assert.ok(a.every((ch) => ch.every(Number.isFinite) && maximum(ch) > 1e-6));
	assert.equal(maximum(a[0].subarray(Math.ceil(cfg.rate * 0.35))), 0);
});

test("bar residual follows the retuned bar and the duration of the contact", () => {
	// With the native contact muted and equal residuals in each band,
	// isolate the transfer from calibration to the noise filters.
	const centres = [400, 800, 1600, 3200];
	const info = {
		level: 1,
		target: { band: centres.map(() => 0.02), coherent: 0.6, contour: 1 },
		bands: centres.map(() => 0),
	};
	function measurement(t, attack, ratio = 1) {
		const bands = noiseBands(centres, 48000, 20000, 1, 42);
		populate(
			bands,
			t,
			0,
			info,
			{
				kind: "bar",
				system: { hz: 400 },
				c: { ratio, hardness: 0.5, velocity: 0.7, texture: 1, limit: 20000 },
				net: { actuator: { texture: 0 } },
				fit: { event: false, amount: 1 },
			},
			attack,
		);
		const top = bands.at(-1).levels[0];
		assert.ok(top > 0);
		return bands.map((b) => b.levels[0] / top);
	}
	assert.deepEqual(measurement(0, 0.002), [1, 1, 1, 1]);
	const late = measurement(0.5, 0.001);
	assert.ok(diff(late, [0.1, 0.55, 1, 1]) < 1e-6);
	const raised = measurement(0.5, 0.001, 2);
	assert.ok(diff(raised.slice(1), [0.1, 0.55, 1]) < 1e-6);
	assert.ok(measurement(0.01, 0.002)[0] > measurement(0.01, 0.0005)[0]);
});

test("a tuned bar rings in the same modes with or without diffuse sound", () => {
	const bars = load("xylophone");
	const settings = { seconds: 0.42, rate: 48000, velocity: 0.7, seed: 61 };
	const note = prepare(bars, 26, settings);
	const quiet = prepare(bars, 26, { ...settings, texture: 0 });
	assert.ok(note.texture.length > 0);
	assert.equal(quiet.texture.length, 0);
	assert.deepEqual(note.waves, quiet.waves);
	assert.deepEqual(observer(note)(0.071), observer(quiet)(0.071));
	const full = render(note);
	assert.ok(diff(full[0], render(quiet)[0]) > 1e-6);
	const streaming = new Renderer(note);
	let start = 0;
	for (const width of [19, 231, 973, 4147, note.c.frames - 5370]) {
		const next = streaming.read(width);
		for (const ch of [0, 1]) {
			assert.deepEqual(next[ch], full[ch].slice(start, start + width));
		}
		start += width;
	}
	assert.equal(start, note.c.frames);
});

test("coherence scales the fitted residual only after the initial contact", () => {
	function residual(slug, t, coherent = 0.8) {
		const bands = noiseBands([1700], 48000, 20000, 1, 42);
		populate(
			bands,
			t,
			0,
			{
				level: 1,
				target: { band: [0.02], coherent, contour: 1 },
				bands: [0],
			},
			{
				kind: "wire",
				system: { hz: 400, motion: {} },
				contact: 0.2,
				c: { ratio: 1, hardness: 0.5, velocity: 0.7, texture: 1, limit: 20000 },
				net: { origin: { slug }, actuator: { texture: 0 } },
				fit: { event: false, amount: 1 },
			},
			0.002,
		);
		return bands[0].levels[0];
	}
	for (const slug of [
		"bassoon",
		"classical-guitar",
		"electric-guitar",
		"flute",
		"horn",
		"recorder",
		"saxophone",
		"trombone",
		"tuba",
	]) {
		assert.equal(residual(slug, 0), residual("clarinet", 0));
		assert.equal(residual(slug, 0.5, 0), residual("piano", 0.5, 0));
		for (const t of [0.004, 0.023, 0.13, 0.5]) {
			const reference = residual("oboe", t);
			const ratio = residual(slug, t) / reference;
			assert.ok(Math.abs(ratio - (0.6 + 0.4 * Math.exp(-t / 0.023))) < 1e-7);
			assert.equal(residual("bagpipe", t), reference);
		}
	}
});

test("a calibrated pluck keeps the same modal motion and uncalibrated sound", () => {
	const controls = { seconds: 0.36, velocity: 0.68, seed: 19 };
	const source = structuredClone(program);
	// Use the same geometry and fit with an unlisted origin as a control.
	source.instrument.origin.slug = "control";
	const pair = (extra) =>
		[program, source].map((p) => prepare(p, 21, { ...controls, ...extra }));
	const [now, before] = pair({});
	assert.deepEqual(now.waves, before.waves);
	assert.deepEqual(observer(now)(0.18), observer(before)(0.18));
	assert.ok(diff(render(now)[0], render(before)[0]) > 1e-6);
	for (const extra of [{ texture: 0 }, { calibration: 0 }]) {
		const [a, b] = pair(extra);
		assert.deepEqual(render(a), render(b));
	}
});

test("direct and clean fit the same electric string without changing its controls", () => {
	const guitar = load("electric-guitar");
	const pluck = (technique, calibration = 1, velocity = 0.3) =>
		prepare(guitar, 48, {
			technique,
			calibration,
			velocity,
			seconds: 0.23,
			seed: 34,
		});
	for (const strength of [0.3, 0.45, 0.6]) {
		const direct = pluck("main", 1, strength);
		const clean = pluck("clean", 1, strength);
		assert.equal(direct.f0, clean.f0);
		assert.deepEqual(direct.ids, clean.ids);
		const raw = render(direct);
		assert.deepEqual(raw, render(pluck(undefined, 1, strength)));
		const processed = render(clean);
		for (const side of [0, 1]) {
			assert.ok(diff(raw[side], processed[side]) > 1e-5);
			assert.ok(processed[side].every(Number.isFinite));
		}
	}
	const a = pluck("main", 0),
		b = pluck("clean", 0);
	assert.deepEqual(a.waves, b.waves);
	assert.deepEqual(render(a), render(b));
});

test("paired efforts vary the supported response and stop at its measured boundaries", () => {
	for (const slug of ["electric-guitar", "bassoon", "harmonica", "saxophone"]) {
		const { response: data } = load(slug).instrument;
		const tags = slug === "electric-guitar" ? ["clean", "main"] : ["main"];
		for (const tag of tags) {
			const g = data.gestures.find((v) => v.name === tag);
			assert.equal(g.touch.length, 2);
			const [low, high] = g.touch;
			const mid = (low + high) / 2;
			const note = g.notes[Math.floor(g.notes.length / 2)];
			const at = (effort) => {
				const fit = response(data, tag, note, effort, 1);
				assert.equal(fit.tag, tag);
				return fit.at(0.04).band;
			};
			assert.deepEqual(at(0.01), at(low));
			assert.deepEqual(at(1), at(high));
			assert.ok(diff(at(low), at(mid)) > 1e-5);
			assert.ok(diff(at(high), at(mid)) > 1e-5);
			assert.ok(diff(at(mid - 1e-7), at(mid + 1e-7)) < 1e-4);
		}
	}
});

test("one bow stroke retains its diffuse field across oversampled exports", () => {
	const cello = load("cello");
	// Removing the tones makes this sensitive even if they carry most of
	// the energy. Only compare physical times shared by both sample grids.
	const bow = (rate, seed = 964) => {
		const voice = prepare(cello, 5, { rate, seed, seconds: 0.375 });
		assert.ok(voice.texture.length);
		return render({ ...voice, waves: [] });
	};
	const ref = bow(48000);
	const twice = bow(96000);
	const four = bow(192000);
	for (const out of [bow(88200), twice, bow(176400), four]) {
		for (const [side, samples] of out.entries()) {
			const source = ref[side];
			let count = 0,
				energy = 0,
				error = 0;
			for (let i = 0; i < source.length; i++) {
				const position = (i * samples.length) / source.length;
				if (!Number.isInteger(position)) continue;
				count++;
				energy += source[i] ** 2;
				error += (source[i] - samples[position]) ** 2;
			}
			assert.ok(count >= 220 && energy > 1e-5);
			assert.ok(error < energy * 1e-5, "less than 50 dB of agreement");
		}
	}
	const changed = bow(192000, 965);
	for (const [side, samples] of twice.entries()) {
		const down = four[side].filter((_, i) => i % 2 === 0);
		assert.ok(diff(samples, down) < 1e-7);
		assert.ok(diff(four[side], changed[side]) > 0.001);
	}
});
