// SPDX-License-Identifier: MIT
// Local measurement adapter. Training sends an omitted fit and a table
// derived only from that fit. Replay always uses the shipped program path.
import { once } from "node:events";
import { createInterface } from "node:readline";
import { render } from "../player/audio.mjs";
import { prepare } from "../player/perform.mjs";
import { applyBalance } from "../playing/balance.mjs";
import { prepareGesture, responseProfile } from "../playing/gesture.mjs";

let program;
for await (const line of createInterface({
	input: process.stdin,
	crlfDelay: Infinity,
})) {
	const item = JSON.parse(line);
	if (item.instrument) {
		program = item;
		continue;
	}
	const { port, settings } = item;
	let voice;
	if (program.development) {
		voice = prepare(program, port, settings);
		applyBalance(voice, program.development[voice.tag]);
	} else if (program.candidates) {
		voice = prepare(program, port, settings);
		applyBalance(voice, responseProfile(voice, program.candidates));
	} else {
		voice = prepareGesture(program, port, settings);
	}
	const [left, right] = render(voice);
	const bytes = Buffer.allocUnsafe(4 + 4 * left.length);
	bytes.writeUInt32LE(left.length);
	for (let i = 0; i < left.length; i++)
		bytes.writeFloatLE(0.5 * (left[i] + right[i]), 4 + i * 4);
	if (!process.stdout.write(bytes)) await once(process.stdout, "drain");
}
