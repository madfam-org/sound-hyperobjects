// SPDX-License-Identifier: MIT
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { Renderer, levelAt, render } from "../player/audio.mjs";
import { observer } from "../player/motion.mjs";
import { phase, prepare } from "../player/perform.mjs";
import { applyBalance } from "./balance.mjs";
import { prepareGesture } from "./gesture.mjs";
import { crossing, hasCourses } from "./stroke.mjs";

function load(slug) {
	const root =
		process.env.SOUND_COMMONS_ROOT ??
		fileURLToPath(new URL("../../../", import.meta.url));
	const source = `
import json, sys
from pathlib import Path
from hyperobjects_sound import read_complex
from hyperobjects_sound.graph import compile_program
graph = read_complex(Path(sys.argv[1]) / sys.argv[2] / "project.json")["graph"]
print(json.dumps(compile_program(graph), allow_nan=False))
`;
	return JSON.parse(
		execFileSync(process.env.PYTHON ?? "python", ["-c", source, root, slug], {
			maxBuffer: 16 << 20,
		}),
	);
}

function near(a, b) {
	assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);
}

const mandolin = load("mandolin");

test("one real stop-to-saddle path per string across all six course designs", () => {
	let count = 0;
	for (const slug of [
		"mandolin",
		"lute",
		"oud",
		"qanun",
		"baglama",
		"charango",
	]) {
		const net = (slug === "mandolin" ? mandolin : load(slug)).instrument;
		assert.ok(hasCourses(net));
		for (const port of net.ports) {
			const ids = port.sources;
			if (ids.length < 2) continue;
			count++;
			for (const contact of [0.02, 0.67, 0.98]) {
				const voice = { net, port, ids, c: { contact } };
				const forward = crossing(voice, "forward");
				const reverse = crossing(voice, "reverse").reverse();
				const total = forward.at(-1).seconds;
				assert.ok(total > 0.002 && total < 0.008);
				for (const [i, event] of forward.entries()) {
					assert.equal(event.source, ids[i]);
					const { start_mm, contact: string } = net.systems[ids[i]].motion;
					const end = net.structure.contacts[string].ends_mm[1];
					for (let j = 0; j < 3; j++) {
						near(
							event.point[j],
							(1 - contact) * start_mm[j] + contact * end[j],
						);
					}
					near(event.seconds + reverse[i].seconds, total);
					assert.equal(event.source, reverse[i].source);
					if (i) {
						const previous = forward[i - 1];
						near(
							1000 * (event.seconds - previous.seconds),
							Math.hypot(...event.point.map((v, j) => v - previous.point[j])),
						);
					}
				}
			}
		}
	}
	assert.equal(count, 517);
});

test("the second string is still until the pick reaches it", () => {
	const common = { seconds: 0.15, contact: 0.43 };
	const original = prepare(mandolin, 7, common);
	const originalAudio = render(original);
	assert.deepEqual(render(prepareGesture(mandolin, 7, common)), originalAudio);
	for (const stroke of ["forward", "reverse"]) {
		const voice = prepareGesture(mandolin, 7, { ...common, stroke });
		const [first, last] = voice.crossings;
		const at = observer(voice);
		const before = at(last.seconds / 2);
		const firstIndex = voice.ids.indexOf(first.source);
		const lastIndex = voice.ids.indexOf(last.source);
		assert.ok(before.span[firstIndex].points.some((x) => x !== 0));
		assert.ok(before.span[lastIndex].points.every((x) => x === 0));
		assert.ok(
			at(last.seconds + 0.001).span[lastIndex].points.some((x) => x !== 0),
		);
		const i = voice.waves.findIndex(
			(w) => w.source === last.source && w.delay > 0,
		);
		const w = voice.waves[i],
			prior = original.waves[i];
		near(w.delay - prior.delay, last.seconds);
		for (const t of [0.00018, 0.00235, 0.01471, 0.1072]) {
			near(levelAt(voice, w, t + last.seconds), levelAt(original, prior, t));
			near(phase(w, t + last.seconds, voice.c), phase(prior, t, original.c));
		}
		assert.notDeepEqual(render(voice)[0], originalAudio[0]);
	}
});

test("no pick lag on a single lute string, hammer or wheel", () => {
	const lute = load("lute");
	const single = lute.instrument.ports.findIndex((p) => p.sources.length === 1);
	const base = { seconds: 0.08 };
	const request = { ...base, stroke: "reverse" };
	assert.deepEqual(
		render(prepareGesture(lute, single, request)),
		render(prepare(lute, single, base)),
	);
	for (const slug of ["piano", "hurdy-gurdy"]) {
		const program = load(slug);
		assert.equal(hasCourses(program.instrument), false);
		const multi = program.instrument.ports.findIndex(
			(p) => p.sources.length > 1,
		);
		assert.throws(
			() => prepareGesture(program, multi, request),
			/plucked course/,
		);
	}
	assert.throws(
		() => prepareGesture(mandolin, 0, { stroke: "side" }),
		RangeError,
	);
});

test("fractional arrivals agree across buffer boundaries on a triple course", () => {
	const program = load("baglama");
	const port = program.instrument.ports.findIndex(
		(p) => p.sources.length === 3,
	);
	for (const rate of [24000, 44100, 48000, 96000, 192000]) {
		const voice = prepareGesture(program, port, {
			rate,
			stroke: "reverse",
			seconds: 0.054,
		});
		const expected = render(voice);
		const source = new Renderer(voice);
		let cursor = 0;
		for (const frames of [1, 33, 213, 517, voice.c.frames - 764]) {
			const block = source.read(frames);
			for (const ch of [0, 1]) {
				assert.ok(
					block[ch].every((x) => Number.isFinite(x) && Math.abs(x) < 1),
				);
				assert.deepEqual(
					block[ch],
					expected[ch].subarray(cursor, cursor + frames),
				);
			}
			cursor += frames;
		}
		assert.equal(source.remaining, 0);
	}
});

test("changing mallet noise preserves bar displacement and partial levels", () => {
	const program = load("marimba");
	const port = program.instrument.ports.findIndex((p) => p.note === 79);
	assert.ok(port >= 0);
	const settings = { seconds: 0.32, velocity: 0.68 };
	const wet = prepareGesture(program, port, settings);
	const dry = prepareGesture(program, port, { ...settings, texture: 0 });
	assert.equal(wet.balanced, true);
	assert.equal(dry.balanced, true);
	assert.ok(wet.texture.length);
	assert.equal(dry.texture.length, 0);
	assert.deepEqual(wet.waves, dry.waves);
	assert.deepEqual(
		wet.waves,
		prepareGesture(program, port, { ...settings, texture: 2 }).waves,
	);
	assert.notDeepEqual(render(wet), render(dry));
	const a = observer(wet),
		b = observer(dry);
	for (const t of [0.002, 0.1, 0.037, 0.1]) assert.deepEqual(a(t), b(t));
});

test("each group retains its peak power when the two attacks occur at different times", () => {
	const source = (hz, levels) => ({ hz, levels: Float64Array.from(levels) });
	const power = (items) =>
		Math.max(
			...items[0].levels.map((_, k) =>
				items.reduce((p, m) => p + m.levels[k] ** 2, 0),
			),
		);
	const times = [0, 0.006, 0.052, 0.29, 0.7];
	const waves = [
		source(180, [0, 0.1, 1, 0.3, 0]),
		source(1100, [0, 0.3, 0.5, 0.8, 0]),
	];
	const texture = [
		source(2400, [0, 0.8, 0.3, 0.1, 0]),
		source(3500, [0, 1, 0.09, 0.2, 0]),
	];
	const voice = { waves, texture, times, f0: 180, fit: { times, amount: 1 } };
	const profile = {
		body: [1, -1, 0.5].map((k) =>
			Array.from({ length: 16 }, (_, i) => (i - 8) * k),
		),
		gain: [0, 8, -9, 12, -6],
	};
	const before = [power(waves), power(texture)];
	const dry = structuredClone({ ...voice, texture: [] });
	const noise = structuredClone({ ...voice, waves: [] });
	applyBalance(voice, profile);
	applyBalance(dry, profile);
	applyBalance(noise, profile);
	assert.deepEqual(waves, dry.waves);
	assert.deepEqual(texture, noise.texture);
	for (const [i, group] of [waves, texture].entries()) {
		assert.ok(Math.abs(power(group) - before[i]) < 1e-12);
		for (const m of group) {
			assert.equal(m.peak, Math.max(...m.levels));
			assert.equal(m.levels[0], 0);
		}
	}
});

test("a retained response changes radiation and leaves solved frequencies and timings intact", () => {
	const program = load("classical-guitar");
	const base = { seconds: 0.31, contact: 0.37, calibration: 1, velocity: 0.68 };
	const old = prepare(program, 62, base);
	const voice = prepareGesture(program, 62, base);
	assert.equal(voice.balanced, true);
	assert.equal(voice.contact, old.contact);
	assert.equal(voice.f0, old.f0);
	assert.deepEqual(voice.times, old.times);
	assert.deepEqual(voice.c, old.c);
	const poles = (plan) =>
		plan.waves.map(({ source, hz, delay, phase, life }) => ({
			source,
			hz,
			delay,
			phase,
			life,
		}));
	assert.deepEqual(poles(voice), poles(old));
	const adjustedField = observer(voice);
	const originalField = observer(old);
	let changed = false;
	for (const t of [0.002, 0.18, 0.023, 0.18]) {
		const a = adjustedField(t);
		const b = originalField(t);
		assert.equal(a.frame, b.frame);
		assert.deepEqual(a.span, b.span);
		assert.deepEqual(a.board, b.board);
		assert.deepEqual(a.colours, b.colours);
		if (a.energy !== b.energy) changed = true;
	}
	assert.ok(changed);
	const original = render(old);
	assert.deepEqual(
		render(prepareGesture(program, 62, { ...base, balance: false })),
		original,
	);
	const heard = render(voice);
	assert.notDeepEqual(heard, original);
	const source = new Renderer(voice);
	let cursor = 0;
	while (source.remaining) {
		const channels = source.read(Math.min(source.remaining, 1591));
		for (const [i, block] of channels.entries()) {
			assert.deepEqual(block, heard[i].subarray(cursor, cursor + block.length));
			assert.ok(block.every((v) => Number.isFinite(v) && Math.abs(v) < 1));
		}
		cursor += channels[0].length;
	}
	assert.equal(cursor, voice.c.frames);
	for (const options of [
		{ calibration: 0 },
		{ technique: "nail" },
		{ technique: "tasto" },
	]) {
		const test = { ...base, ...options };
		const v = prepareGesture(program, 62, test);
		assert.equal(v.balanced, undefined);
		assert.deepEqual(render(v), render(prepare(program, 62, test)));
	}
	const net = program.instrument;
	for (const change of [
		{ origin: { ...net.origin, twin: "0".repeat(64) } },
		{ response: { ...net.response, ids: net.response.ids.slice(1) } },
	]) {
		const other = prepareGesture(
			{ ...program, instrument: { ...net, ...change } },
			62,
			base,
		);
		assert.equal(other.balanced, undefined);
		assert.deepEqual(render(other), original);
	}
});

test("a muted strike does not inherit the natural response of a drum or tabla", () => {
	for (const model of ["drum-kit", "tabla"]) {
		const program = load(model);
		let supported = 0;
		for (const index of program.instrument.ports.keys()) {
			const natural = prepareGesture(program, index, { seconds: 0.075 });
			if (!natural.balanced) continue;
			supported++;
			const request = { seconds: 0.075, technique: "mute" };
			const muted = prepareGesture(program, index, request);
			assert.equal(muted.tag, natural.tag);
			assert.equal(!!muted.balanced, false);
			assert.deepEqual(render(muted), render(prepare(program, index, request)));
			const named = prepareGesture(program, index, {
				seconds: 0.075,
				technique: natural.tag,
			});
			assert.equal(named.balanced, true);
			assert.deepEqual(render(named), render(natural));
		}
		assert.ok(supported > 0);
	}
});

test("all three checked viola plucks keep the original poles and a separate pizzicato fit", () => {
	const program = load("viola");
	const settings = { seconds: 0.12, velocity: 0.28, technique: "pizzicato" };
	for (const port of [4, 67, 106]) {
		const v = prepareGesture(program, port, settings);
		const original = prepare(program, port, settings);
		assert.equal(v.balanced, true);
		assert.equal(v.fit.tag, settings.technique);
		assert.equal(v.f0, original.f0);
		assert.deepEqual(
			v.waves.map((w) => w.hz),
			original.waves.map((w) => w.hz),
		);
		assert.notDeepEqual(render(v), render(original));
		const control = prepareGesture(program, port, {
			...settings,
			balance: false,
		});
		assert.deepEqual(render(control), render(original));
	}
});

test("full and partial calibration stay finite at a wide range of rates", () => {
	const program = load("cello");
	for (const rate of [24000, 44100, 48000, 96000, 192000]) {
		for (const strength of [0.001, 0.28, 1]) {
			const voice = prepareGesture(program, 8, {
				rate,
				seconds: 0.075,
				calibration: strength,
				technique: "pizzicato",
			});
			assert.equal(!!voice.balanced, strength >= 0.01);
			const channels = render(voice);
			for (const channel of channels) {
				assert.ok(channel.every((x) => Number.isFinite(x) && Math.abs(x) < 1));
				assert.ok(channel.some((x) => Math.abs(x) > 1e-6));
			}
			const at = observer(voice);
			assert.ok(at(0.017).span.every((s) => s.points.every(Number.isFinite)));
		}
	}
});
