/* Practice tracking, kept on this computer only. An attempt is "recognised" or "not recognised": a yes/no about what the
   model saw in a time window. It is never a percentage and never the model's confidence presented as correctness. */
export interface Tally { attempts: number; recognised: number; last: "recognised" | "missed" | null; at: string | null }
export type Book = Record<string, Tally>;

const KEY = "gestro.academy";
export const load = (): Book => {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "{}") as Book; } catch { return {}; }
};
export function record(book: Book, id: string, recognised: boolean, now = new Date()): Book {
  const old = book[id] ?? { attempts: 0, recognised: 0, last: null, at: null };
  const next = { ...book, [id]: { attempts: old.attempts + 1, recognised: old.recognised + (recognised ? 1 : 0), last: recognised ? "recognised" as const : "missed" as const, at: now.toISOString() } };
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* storage is optional */ }
  return next;
}
export const completed = (t: Tally | undefined): boolean => !!t && t.recognised >= 3;
export function totals(book: Book): { attempts: number; recognised: number; completed: number } {
  const all = Object.values(book);
  return { attempts: all.reduce((a, t) => a + t.attempts, 0), recognised: all.reduce((a, t) => a + t.recognised, 0), completed: all.filter(completed).length };
}
export const clear = (): Book => { try { localStorage.removeItem(KEY); } catch { /* optional */ } return {}; };
