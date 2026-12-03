import { describe, expect, it } from "vitest";
import { glossary, quizzes, trackNames, tools } from "./knowledge-data";

describe("knowledge data", () => {
  it("has at least four learning tracks", () => {
    expect(trackNames.length).toBeGreaterThanOrEqual(4);
  });

  it("gives every track at least seven questions", () => {
    for (const name of trackNames) {
      expect(quizzes[name].length, name).toBeGreaterThanOrEqual(7);
    }
  });

  it("keeps every question well formed", () => {
    for (const name of trackNames) {
      for (const question of quizzes[name]) {
        expect(question.options.length).toBeGreaterThanOrEqual(3);
        expect(question.correct).toBeGreaterThanOrEqual(0);
        expect(question.correct).toBeLessThan(question.options.length);
        expect(question.explanation.length).toBeGreaterThan(20);
      }
    }
  });

  it("has a non-empty glossary and tool list", () => {
    expect(glossary.length).toBeGreaterThan(10);
    expect(tools.length).toBeGreaterThan(5);
  });
});
