// SPDX-License-Identifier: MIT
// Local evaluation harness. Read newline-delimited JSON. A program is
// followed by gesture requests. The engine has no reference or file access.

import { once } from "node:events";
import { createInterface } from "node:readline";
import { render } from "./audio.mjs";
import { prepare } from "./perform.mjs";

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
	const plan = prepare(program, item.port, item.settings);
	const [left, right] = render(plan);
	const bytes = Buffer.allocUnsafe(4 + 4 * left.length);
	bytes.writeUInt32LE(left.length);
	for (let i = 0; i < left.length; i++)
		bytes.writeFloatLE(0.5 * (left[i] + right[i]), 4 + i * 4);
	if (!process.stdout.write(bytes)) await once(process.stdout, "drain");
}
