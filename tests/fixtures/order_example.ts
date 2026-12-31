import { transitionOrder } from "../../benchmarks/dev/order_01_cancelled_to_refunded.ts";

if (!transitionOrder("CREATED", "PAID")) throw new Error("Expected a valid transition");
if (transitionOrder("CREATED", "DELIVERED")) throw new Error("Unexpected skipped state");
if (!transitionOrder("CANCELLED", "REFUNDED")) throw new Error("Expected the documented example behavior");
console.log("order example checks passed");
