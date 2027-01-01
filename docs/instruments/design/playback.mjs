// SPDX-License-Identifier: MIT
// The audit supplies one compiled graph over stdin. No samples or CAD runtime.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Renderer } from "../player/audio.mjs";
import { observer } from "../player/motion.mjs";
import { prepare } from "../player/perform.mjs";
import { prepareGesture, responseProfile } from "../playing/gesture.mjs";
import { hasCourses } from "../playing/stroke.mjs";

const program = JSON.parse(readFileSync(0, "utf8"));
const net = program.instrument;
const all = process.argv[2] === "all";
const playing = process.argv[3] === "playing";
const courses = playing && hasCourses(net);
const ports = net.ports.map((_, i) => i);
const selected = all
	? ports
	: [...new Set([0, Math.floor(ports.length / 2), ports.length - 1])];
const live = { rate: 48000, seconds: 0.278, velocity: 0.68, live: true };
const trials = all
	? [
			live,
			{ ...live, rate: 44100, velocity: 0.18 },
			{ ...live, rate: 96000, velocity: 1, live: false },
			{
				rate: 24000, seconds: 0.136, velocity: 0.06, live: true,
				contact: 0, cents: -1200, hardness: 0,
				technique: net.actuator.sustain ? "short" : "main",
			},
			{
				rate: 44100, seconds: 0.136, velocity: 1, live: true,
				contact: 1, cents: 1200, hardness: 1,
			},
		]
	: [live];

// Observers reuse their arrays. Keep a copy before seeking backwards.
function fields(view) {
	const data = [];
	for (const s of view.span) {
		data.push(s.points);
		if (s.lateral) data.push(s.lateral);
		if (s.rotation) data.push(s.rotation);
		if (s.radial) data.push(...s.radial);
	}
	if (view.board) data.push(view.board.points);
	return data;
}

for (const port of selected) {
	for (const args of trials) {
		const key = `${net.origin.slug}:${port}@${args.rate}`;
		const settings = courses
			? { ...args, stroke: (port + trials.indexOf(args)) % 2 ? "reverse" : "forward" }
			: args;
		const v = (playing ? prepareGesture : prepare)(program, port, settings);
		assert.ok(v.waves.length, key);
		if (playing) {
			assert.equal(!!v.balanced, !!responseProfile(v), key);
			if (courses) assert.equal(v.crossings.length, v.ids.length, key);
			for (const source of [...v.waves, ...v.texture]) {
				assert.equal(source.levels.length, v.times.length, key);
				assert.ok(Number.isFinite(source.peak) && source.peak >= 0, key);
			}
		}
		const at = observer(v);
		const first = fields(at(0.053)).map((x) => x.slice());
		assert.ok(first.length && first.every((x) => x.every(Number.isFinite)), key);
		at(0.0081);
		const back = fields(at(0.053));
		assert.equal(back.length, first.length, key);
		for (const [i, row] of back.entries()) assert.deepEqual(row, first[i], key);

		const source = new Renderer(v);
		let peak = 0;
		const prefix = source.read(Math.round(args.rate * 0.04));
		const tail = source.read(source.remaining);
		assert.equal(source.remaining, 0, key);
		for (const pair of [prefix, tail]) {
			assert.equal(pair.length, 2, key);
			assert.equal(pair[0].length, pair[1].length, key);
			for (const channel of pair) {
				for (const value of channel) peak = Math.max(peak, Math.abs(value));
			}
		}
		assert.equal(prefix[0].length + tail[0].length, v.c.frames, key);
		assert.ok(peak > 1e-6 && peak < 1, `${key}: invalid peak ${peak}`);
	}
}
process.stdout.write(String(selected.length * trials.length));
