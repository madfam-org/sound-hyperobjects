// SPDX-License-Identifier: MIT
import { prepare } from "../player/perform.mjs";
import { applyStroke } from "./stroke.mjs";

// Make one shared plan for the audio renderer and the spatial observer.
export function prepareGesture(program, index, settings = {}) {
	const voice = prepare(program, index, settings);
	if (settings.stroke != null) applyStroke(voice, settings.stroke);
	return voice;
}
