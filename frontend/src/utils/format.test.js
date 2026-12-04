import { describe, expect, it } from "vitest";
import { initials, isOverdue, priorityLabel, statusLabel, timeAgo } from "./format";

describe("format helpers", () => {
  it("labels statuses and priorities", () => {
    expect(statusLabel("in_progress")).toBe("In Progress");
    expect(priorityLabel("high")).toBe("High");
  });

  it("builds initials", () => {
    expect(initials("Ada Lovelace")).toBe("AL");
    expect(initials("grace")).toBe("G");
  });

  it("detects overdue tasks", () => {
    const today = new Date("2030-01-10T12:00:00");
    expect(isOverdue({ due_date: "2030-01-09", status: "todo" }, today)).toBe(true);
    expect(isOverdue({ due_date: "2030-01-10", status: "todo" }, today)).toBe(false);
    expect(isOverdue({ due_date: "2030-01-09", status: "completed" }, today)).toBe(false);
    expect(isOverdue({ due_date: null, status: "todo" }, today)).toBe(false);
  });

  it("formats relative time", () => {
    const now = new Date("2030-01-10T12:00:00Z");
    expect(timeAgo("2030-01-10T11:59:50Z", now)).toBe("just now");
    expect(timeAgo("2030-01-10T11:00:00Z", now)).toBe("1 hour ago");
    expect(timeAgo("2030-01-07T12:00:00Z", now)).toBe("3 days ago");
  });
});
