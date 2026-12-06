import { describe, expect, it } from "vitest";
import { parseSse } from "../api/alerts";

describe("parseSse", () => {
  it("returns whole events and keeps the unfinished tail", () => {
    const text =
      'retry: 5000\n\nid: 1\nevent: alert\ndata: {"id":1}\n\n: keepalive\n\nevent: alert\ndata: {"i';
    const { events, rest } = parseSse(text);
    expect(events).toEqual([{ event: "alert", data: '{"id":1}' }]);
    expect(rest).toBe('event: alert\ndata: {"i');
  });
});
