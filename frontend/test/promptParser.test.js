import test from "node:test";
import assert from "node:assert/strict";
import { understandPrompt } from "../src/promptParser.js";

test("parses the default restaurant prospect brief", () => {
  assert.deepEqual(
    understandPrompt("Find 25 restaurants in the United States that need better Instagram reels and have a public contact email"),
    { niche: "restaurants", location: "United States", service: "Video Editing", quantity: 25 }
  );
});

test("parses a named city and graphic design service", () => {
  assert.deepEqual(
    understandPrompt("Find 20 dentists in London who need graphic design and have a public email"),
    { niche: "dentists", location: "London", service: "Graphic Design", quantity: 20 }
  );
});

test("maps near me to the user's known city", () => {
  assert.deepEqual(
    understandPrompt("Find 15 gyms near me needing video editing"),
    { niche: "gyms", location: "Lucknow, India", service: "Video Editing", quantity: 15 }
  );
});

test("parses nearby as the local city without adding it to the niche", () => {
  assert.deepEqual(
    understandPrompt("Find 10 gyms nearby"),
    { niche: "gyms", location: "Lucknow, India", service: "Video Editing", quantity: 10 }
  );
});

test("detects social media management without misclassifying reels editing", () => {
  assert.equal(understandPrompt("Find 10 salons in Mumbai to manage their Instagram").service, "Social Media Management");
  assert.equal(understandPrompt("Find 10 restaurants in Mumbai for Instagram reels").service, "Video Editing");
  assert.equal(understandPrompt("Find 10 cafes in Delhi that need better social media").service, "Social Media Management");
});

test("recognizes website and SEO requests", () => {
  assert.equal(understandPrompt("Find 12 clinics in Delhi that need a website").service, "Web Development");
  assert.equal(understandPrompt("Find 8 law firms in India that need SEO").service, "SEO");
});

test("clamps requested quantity to supported limits", () => {
  assert.equal(understandPrompt("Find 2 restaurants in London").quantity, 5);
  assert.equal(understandPrompt("Find 99 restaurants in London").quantity, 50);
});
