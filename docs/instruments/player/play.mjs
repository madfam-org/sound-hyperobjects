// SPDX-License-Identifier: MIT
// Standalone reference player for the output of ho-sound program.
import { readFileSync, writeFileSync } from "node:fs";
import { parseArgs } from "node:util";
import { render, wav } from "./audio.mjs";
import { prepare } from "./perform.mjs";

const names = [
	"out",
	"rate",
	"velocity",
	"seconds",
	"gate",
	"contact",
	"hardness",
	"airRiseMs",
	"calibration",
	"cents",
	"seed",
	"technique",
];
const { values, positionals } = parseArgs({
	allowPositionals: true,
	options: {
		...Object.fromEntries(names.map((k) => [k, { type: "string" }])),
		list: { type: "boolean" },
	},
});
const [file, number] = positionals;
if (
	!file ||
	positionals.length > 2 ||
	(!values.list && (!values.out || number === undefined))
) {
	throw new Error(
		"Usage: node play.mjs PROGRAM.json --list | PROGRAM.json PORT --out NEW.wav [--seconds 4] [--velocity 0.68]",
	);
}
const program = JSON.parse(readFileSync(file, "utf8"));
const net = program.instrument;
if (!net)
	throw new Error("Compile a performance graph with ho-sound program first");
if (values.list) {
	for (const [i, p] of net.ports.entries())
		console.log(
			[
				i,
				p.label.en,
				p.label.es,
				p.node,
				...p.sources.map((j) => net.systems[j].node),
			].join("\t"),
		);
} else {
	const opts = {};
	for (const [k, v] of Object.entries(values)) {
		if (k !== "out") opts[k] = k === "technique" ? v : Number(v);
	}
	const voice = prepare(program, Number(number), opts);
	writeFileSync(values.out, wav(render(voice), voice.c.rate), { flag: "wx" });
	console.log(
		JSON.stringify({
			model: net.origin.slug,
			port: voice.index,
			part: voice.port.node,
			rate: voice.c.rate,
			samples: voice.c.frames,
			components: voice.waves.length,
			reference_hz: voice.f0,
			...(opts.airRiseMs ? { air_rise_ms: opts.airRiseMs } : {}),
		}),
	);
}
