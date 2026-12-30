// SPDX-License-Identifier: MIT
// A compact free-frequency probe derived from one solved configuration.
// It is independent of the calibration surfaces and does not replace the
// full performance program.
import { readFileSync } from "node:fs";
import { clamp } from "./math.mjs";
import { prepare } from "./perform.mjs";

const program = JSON.parse(readFileSync(0, "utf8"));
const index = program.port;
const v = prepare(program, index, {
	calibration: 0,
	expression: 0,
	vibrato: 0,
	seconds: 2.3,
	velocity: 0.64,
	sympathy: 0,
});
const strong = v.waves.filter(
	(w) =>
		w.hz >= 40 &&
		w.hz <= 19800 &&
		w.peak > 1e-8 &&
		w.role !== "body" &&
		w.role !== "frame" &&
		w.role !== "cross" &&
		w.role !== "onset",
);
if (!strong.length) throw new Error("No resolved probe modes");
const fundamental =
	strong.find(
		(w) => w.source === v.ids[0] && w.harmonic === 1 && w.hz < 5900,
	) ??
	strong.find((w) => Math.abs(w.hz / v.f0 - 1) < 0.025 && w.hz < 5900) ??
	strong.find((w) => w.hz <= 5900);
if (!fundamental) throw new Error("Choose a lower port");
const origin = fundamental.hz;
const reference = Number(origin.toFixed(4));
const gain = Math.max(...strong.map((w) => w.peak));
const modes = [];
function take(m) {
	const ratio = Number((m.hz / origin).toFixed(8));
	if (
		ratio < 1 ||
		ratio > 128 ||
		modes.some((q) => q.ratio === ratio) ||
		reference * ratio > 19990
	)
		return;
	if (modes.length >= 32) return;
	modes.push({
		ratio,
		gain: Math.max(1e-8, Number((m.peak / gain).toFixed(8))),
		t60_s: Number(clamp(m.life, 0.06, 8).toFixed(6)),
	});
}
take(fundamental);
for (const w of strong) take(w);
if (!modes.length || modes[0].ratio !== 1) throw new Error("No probe anchor");
modes.sort((a, b) => a.ratio - b.ratio);
const attack = Number(clamp(fundamental.attack * 1000, 0.1, 50).toFixed(4));
process.stdout.write(JSON.stringify({ reference, attack, modes }));
