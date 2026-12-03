import { describe, expect, it } from "vitest";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { afterEach } from "vitest";
import Quiz from "./Quiz";
import { quizzes, trackNames } from "./knowledge-data";

afterEach(() => cleanup());

describe("Check My Understanding", () => {
  it("starts on the first track with seven questions", () => {
    render(<Quiz />);
    expect(screen.getAllByText(/QUESTION \d\d/)).toHaveLength(quizzes[trackNames[0]].length);
  });

  it("keeps the check button disabled until every question is answered", () => {
    render(<Quiz />);
    const check = screen.getByRole("button", { name: /Check all/ });
    expect((check as HTMLButtonElement).disabled).toBe(true);
  });

  it("scores the answers when all are chosen", () => {
    render(<Quiz />);
    const questions = quizzes[trackNames[0]];
    const articles = screen.getAllByText(/QUESTION \d\d/).map((node) => node.closest("article") as HTMLElement);
    articles.forEach((article, index) => {
      const option = article.querySelectorAll("button")[questions[index].correct] as HTMLButtonElement;
      fireEvent.click(option);
    });
    fireEvent.click(screen.getByRole("button", { name: /Check all/ }));
    expect(screen.getByRole("status").textContent).toContain(`${questions.length} / ${questions.length} correct`);
  });
});
