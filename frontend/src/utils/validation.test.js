import { describe, expect, it } from "vitest";
import { collectErrors, missingForCompletion, validateEmail, validatePassword, validateRequired } from "./validation";

describe("validateEmail", () => {
  it("accepts valid addresses", () => expect(validateEmail("ada@example.com")).toBeNull());
  it("rejects empty and malformed input", () => {
    expect(validateEmail("")).toMatch(/required/);
    expect(validateEmail("ada@")).toMatch(/valid/);
    expect(validateEmail("ada example.com")).toMatch(/valid/);
  });
});

describe("validatePassword", () => {
  it("mirrors the backend rules", () => {
    expect(validatePassword("")).toMatch(/required/);
    expect(validatePassword("short1")).toMatch(/8 characters/);
    expect(validatePassword("onlyletters")).toMatch(/letter and a number/);
    expect(validatePassword("Password123")).toBeNull();
  });
});

describe("validateRequired", () => {
  it("checks presence and length", () => {
    expect(validateRequired("  ", "Name")).toBe("Name is required");
    expect(validateRequired("a", "Name", { min: 2 })).toMatch(/at least 2/);
    expect(validateRequired("abcd", "Name", { max: 3 })).toMatch(/at most 3/);
    expect(validateRequired("ok", "Name")).toBeNull();
  });
});

describe("collectErrors", () => {
  it("returns only failing fields", () => {
    expect(collectErrors({ a: () => null, b: () => "bad" })).toEqual({ b: "bad" });
  });
});

describe("missingForCompletion", () => {
  const complete = { title: "t", description: "d", priority: "high", due_date: "2030-01-01", assignee_id: 1 };
  it("is empty when the task:complete policy would pass", () => expect(missingForCompletion(complete)).toEqual([]));
  it("lists every missing requirement", () => {
    expect(missingForCompletion({ ...complete, assignee_id: null, description: " ", due_date: "" })).toEqual([
      "assignee",
      "description",
      "due date",
    ]);
  });
});
