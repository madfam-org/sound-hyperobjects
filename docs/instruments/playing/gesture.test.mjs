// SPDX-License-Identifier: MIT
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { Renderer, levelAt, render } from "../player/audio.mjs";
import { observer } from "../player/motion.mjs";
import { phase, prepare } from "../player/perform.mjs";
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
