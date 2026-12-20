/* "Try gesture" in the guide: asks the Model test to open with this gesture chosen. Read once, then cleared. */
import { createStore } from "./stores/createStore";

export type TestModelKind = "static_e8" | "dynamic_svm";
export interface TestRequest { model: TestModelKind; expected: string }
export const testRequestStore = createStore<TestRequest | null>(null);
