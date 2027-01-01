// SPDX-License-Identifier: MIT
// Compare a single gesture with the frozen player using the same model,
// effort, sample clock and random seed. Never overwrite an earlier take.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { render, wav } from "../player/audio.mjs";
import { prepare } from "../player/perform.mjs";
import { prepareGesture } from "./gesture.mjs";

const numeric = [
	"velocity",
	"hardness",
	"contact",
	"airRiseMs",
	"seed",
	"cents",
	"calibration",
	"seconds",
	"rate",
	"gate",
	"oscillatorMix",
];
const { values, positionals } = parseArgs({
	allowPositionals: true,
	options: Object.fromEntries(
		[...numeric, "technique", "stroke", "out"].map((k) => [
			k,
			{ type: "string" },
		]),
	),
});
const [file, key] = positionals;
if (!values.out || positionals.length !== 2 || !/^(0|[1-9][0-9]*)$/.test(key)) {
	throw new Error(
		"Usage: node compare.mjs PROGRAM.json PORT --out NEW_FOLDER [--contact 0.67] [--stroke reverse]",
	);
}
const bytes = readFileSync(file);
const program = JSON.parse(bytes.toString("utf8"));
const sha256 = (data) => createHash("sha256").update(data).digest("hex");
const port = Number(key);
const settings = { seconds: 3 };
for (const k of numeric) {
	if (values[k] === undefined) continue;
	const number = Number(values[k]);
	if (!values[k].trim() || !Number.isFinite(number)) throw new RangeError(k);
	settings[k] = number;
}
if (values.technique !== undefined) settings.technique = values.technique;
const old = prepare(program, port, settings);
if (values.stroke !== undefined) settings.stroke = values.stroke;
const current = prepareGesture(program, port, settings);
const point =
	!current.port.controls.shake &&
	(current.kind === "wire" ||
		current.kind === "bar" ||
		current.kind === "film" ||
		current.system.law === "metal-shell");
if (!point && settings.contact != null)
	throw new RangeError("This position has no adjustable contact");
const encode = (voice) => Buffer.from(wav(render(voice), voice.c.rate));
const earlier = encode(old),
	played = encode(current);
const result = {
	model: current.net.origin.slug,
	program_sha256: sha256(bytes),
	assembly: current.net.origin.commit,
	port,
	settings,
	part: current.port.node,
	gesture: current.tag,
	rate: current.c.rate,
	frames: current.c.frames,
	seed: current.c.seed,
	reference_hz: current.f0,
	applied_contact: point ? current.contact : null,
	adjusted: !!current.balanced,
	crossings: current.crossings ?? [],
	identical: played.equals(earlier),
	reference_sha256: sha256(earlier),
	playing_sha256: sha256(played),
};
const report = JSON.stringify(result, null, 2) + "\n";
mkdirSync(values.out);
for (const [name, data] of [
	["reference.wav", earlier],
	["playing.wav", played],
	["comparison.json", report],
]) {
	writeFileSync(join(values.out, name), data, { flag: "wx" });
}
process.stdout.write(report);
