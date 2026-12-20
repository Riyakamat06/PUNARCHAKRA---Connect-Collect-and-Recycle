/**
 * utils.test.js - Engine 4 (Testing)
 *
 * What this file checks: the small helper functions in Frontend/src/utils.js.
 * - ROLE_HOME: the home page of each role. Roles are UPPERCASE (SELLER, DEALER, ADMIN).
 * - cap and label: turn words like PICKED_UP into "Picked up" for the screens.
 * - rid and stat: read the request id and the status from a request object.
 * - rupee: show money as rupees with 2 decimals, or "-" when there is no number.
 * Expected values are worked out by hand from what each function is meant to do.
 * No server, no screen and no login are needed.
 */

// Bring in the functions we want to test.
import { ROLE_HOME, cap, label, rid, stat, rupee } from "../utils";

// Group of tests for the role home pages.
describe("ROLE_HOME", () => {
  // The three roles must go to their own areas.
  test("each uppercase role has its own home page", () => {
    // Seller goes to /seller.
    expect(ROLE_HOME.SELLER).toBe("/seller");
    // Dealer goes to /dealer.
    expect(ROLE_HOME.DEALER).toBe("/dealer");
    // Admin goes to /admin.
    expect(ROLE_HOME.ADMIN).toBe("/admin");
  });

  // A lowercase role must NOT work, so the backend must send uppercase roles.
  test("a lowercase role has no home page", () => {
    // "seller" in small letters is not a key, so the answer is undefined.
    expect(ROLE_HOME.seller).toBeUndefined();
  });
});

// Group of tests for cap (first letter big).
describe("cap", () => {
  // A normal word gets a capital first letter.
  test("makes the first letter a capital", () => {
    // metal becomes Metal.
    expect(cap("metal")).toBe("Metal");
  });
  // Empty or missing text gives an empty string, not an error.
  test("gives an empty string for empty or missing text", () => {
    // Empty text stays empty.
    expect(cap("")).toBe("");
    // null becomes empty text.
    expect(cap(null)).toBe("");
  });
});

// Group of tests for label (status text for screens).
describe("label", () => {
  // Underscores become spaces and only the first letter is a capital.
  test("turns PICKED_UP into Picked up", () => {
    // Expected text is written by hand.
    expect(label("PICKED_UP")).toBe("Picked up");
  });
  // Missing text gives an empty string.
  test("gives an empty string when the text is missing", () => {
    // undefined becomes empty text.
    expect(label(undefined)).toBe("");
  });
});

// Group of tests for rid (request id).
describe("rid", () => {
  // request_id is used first when both fields exist.
  test("prefers request_id over id", () => {
    // request_id 5 wins over id 9.
    expect(rid({ request_id: 5, id: 9 })).toBe(5);
  });
  // id is used when request_id is missing.
  test("falls back to id", () => {
    // Only id exists, so 9 is returned.
    expect(rid({ id: 9 })).toBe(9);
  });
  // A request_id of 0 must not be skipped.
  test("keeps request_id 0", () => {
    // 0 is a real value, so it is returned and id is ignored.
    expect(rid({ request_id: 0, id: 9 })).toBe(0);
  });
});

// Group of tests for stat (status in capital letters).
describe("stat", () => {
  // Lowercase status becomes uppercase.
  test("makes the status uppercase", () => {
    // paid becomes PAID.
    expect(stat({ status: "paid" })).toBe("PAID");
  });
  // No status gives empty text.
  test("gives an empty string when there is no status", () => {
    // An empty object has no status.
    expect(stat({})).toBe("");
  });
});

// Group of tests for rupee (money text).
describe("rupee", () => {
  // Numbers show with the rupee sign and 2 decimals.
  test("shows a number with 2 decimals", () => {
    // 12.5 becomes ₹12.50.
    expect(rupee(12.5)).toBe("₹12.50");
    // A number given as text also works.
    expect(rupee("30")).toBe("₹30.00");
  });
  // Zero is a real amount and must not become a dash.
  test("shows zero as ₹0.00", () => {
    // 0 becomes ₹0.00.
    expect(rupee(0)).toBe("₹0.00");
  });
  // Missing or wrong values show a dash.
  test("shows a dash for missing or non-number values", () => {
    // null gives a dash.
    expect(rupee(null)).toBe("-");
    // Empty text gives a dash.
    expect(rupee("")).toBe("-");
    // Words give a dash.
    expect(rupee("abc")).toBe("-");
  });
});
