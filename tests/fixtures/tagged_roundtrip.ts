import { parseTagged, stringifyTagged } from "../../services/sandbox_runner/tagged_json.ts";

const values = { values: [NaN, Infinity, -Infinity, -0, undefined], text: "example" };
const roundTrip = parseTagged(stringifyTagged(values));
console.log("noise");
console.log(stringifyTagged(roundTrip));
