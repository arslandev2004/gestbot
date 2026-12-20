import { beforeEach, describe, expect, it } from "vitest";
import { clear, completed, load, record, totals } from "../src/features/academy/attempts";
import { aslWords, ASL_LIVE } from "../src/features/academy/asl";
import { ASL_CANDIDATES, ASL_VOCABULARY } from "../src/features/academy/aslVocabulary";

beforeEach(() => localStorage.clear());

describe("practice tracking", () => {
  it("counts attempts and recognitions separately and persists them", () => {
    let book = record({}, "fist", false);
    book = record(book, "fist", true);
    book = record(book, "fist", true);
    expect(book.fist).toMatchObject({ attempts: 3, recognised: 2, last: "recognised" });
    expect(completed(book.fist)).toBe(false);
    book = record(book, "fist", true);
    expect(completed(book.fist)).toBe(true);
    expect(load().fist?.attempts).toBe(4);
    expect(totals(book)).toEqual({ attempts: 4, recognised: 3, completed: 1 });
    expect(clear()).toEqual({});
  });
});

describe("ASL catalogue", () => {
  it("has the model's 250 signs and every candidate word is in it", () => {
    expect(ASL_VOCABULARY).toHaveLength(250);
    for (const id of Object.keys(ASL_CANDIDATES)) expect(ASL_VOCABULARY).toContain(id);
    expect(Object.keys(ASL_CANDIDATES)).toHaveLength(15);
  });
  it("lists candidates first and has a switch for the ASL context", () => {
    const words = aslWords();
    expect(words).toHaveLength(250);
    expect(words.slice(0, 15).every((w) => w.candidate)).toBe(true);
    expect(ASL_LIVE).toBe(true); // the engine exists; it is only on while a person switches it on
  });
});
