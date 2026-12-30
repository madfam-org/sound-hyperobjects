// SPDX-License-Identifier: MIT
// Give the Python field solver independent, seekable samples from the player.
import { readFileSync } from "node:fs";
import { prepare, sweepAt } from "../player/perform.mjs";

const program = JSON.parse(readFileSync(0, "utf8"));
const trials = [];
for (const [from, to, ms] of [
	[0, 60, 100],
	[60, 0, 2400],
	[33, 45, 1000],
	[45, 33, 1000],
]) {
	const v = prepare(program, from, { sweep: { to, ms }, seconds: 3 });
	const samples = [];
	// Include samples between the control knots in both directions.
	for (let k = 0; k <= 383; k++) {
		const { distanceMm, hz } = sweepAt(v, (ms * k) / 383000);
		samples.push([distanceMm, hz]);
	}
	trials.push({ from, to, ms, samples });
}
console.log(JSON.stringify(trials));
