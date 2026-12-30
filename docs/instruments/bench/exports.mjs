// SPDX-License-Identifier: MIT
// One program and gesture per process. The caller verifies both module trees.
import assert from "node:assert/strict";
import { once } from "node:events";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { Renderer, render, wav } from "../player/audio.mjs";
import { prepare } from "../player/perform.mjs";

const { program, port, calibration } = JSON.parse(readFileSync(0, "utf8"));
const previous = (name) =>
	import(pathToFileURL(join(process.argv[2], name)).href);
const old = await previous("audio.mjs");
const { prepare: before } = await previous("perform.mjs");

function verifyStream(voice, data) {
	const stream = new Renderer(voice);
	const sizes = [257, 511, 64, 16381, 7];
	let pos = 0,
		j = 0;
	while (stream.remaining) {
		const part = stream.read(sizes[j++ % sizes.length]);
		for (const [i, lane] of part.entries()) {
			assert.deepEqual(lane, data[i].subarray(pos, pos + lane.length));
		}
		pos += part[0].length;
	}
	assert.equal(pos, voice.c.frames);
}
async function send(data) {
	if (!process.stdout.write(data)) await once(process.stdout, "drain");
}

for (const rate of [48000, 96000, 192000]) {
	const options = { seconds: 3, velocity: 0.68, cents: 0, rate, calibration };
	const original = before(program, port, options);
	const selected = prepare(program, port, options);
	assert.deepEqual(selected.waves, original.waves);
	assert.equal(selected.c.frames, 3 * rate);
	const baseline = old.wav(old.render(original), rate);
	const data = render(selected);
	for (const lane of data)
		assert(lane.every((v) => Number.isFinite(v) && Math.abs(v) < 0.988));
	verifyStream(selected, data);
	const current = wav(data, rate);
	if (rate === 48000) assert.deepEqual(current, baseline);
	await send(baseline);
	if (rate !== 48000) await send(current);
}
