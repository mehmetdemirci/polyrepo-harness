import { expect, test } from "@playwright/test";
import { uniqueEmail } from "./helpers";

test("book 2 tickets in the UI and see the booking and its async notification", async ({ page }) => {
  const email = uniqueEmail("ui");

  await page.goto("/");
  const card = page.getByTestId("event-card").filter({ has: page.getByTestId("book-button") }).first();
  await expect(card).toBeVisible();
  const eventName = await card.getByTestId("event-name").innerText();

  await card.getByTestId("book-button").click();
  await page.getByTestId("email-input").fill(email);
  await page.getByTestId("quantity-input").fill("2");
  await page.getByTestId("submit-booking").click();

  await expect(page.getByTestId("booking-confirmation")).toBeVisible();
  await expect(page.getByTestId("booking-confirmation")).toContainText(eventName);
  const bookingId = (await page.getByTestId("booking-id").innerText()).trim();
  expect(bookingId).not.toBe("");

  await page.getByTestId("nav-my-bookings").click();
  await page.getByTestId("overview-email-input").fill(email);
  await page.getByTestId("load-overview").click();

  const row = page.locator(`[data-testid="booking-row"][data-booking-id="${bookingId}"]`);
  await expect(row).toBeVisible();
  await expect(row).toContainText("2");

  // booking-api -> outbox -> event-publisher -> RabbitMQ -> notification-service worker is asynchronous.
  const notification = page.locator(`[data-testid="notification-row"][data-booking-id="${bookingId}"]`);
  await expect
    .poll(
      async () => {
        await page.getByTestId("load-overview").click();
        await expect(page.getByTestId("load-overview")).toBeEnabled();
        return notification.count();
      },
      { timeout: 15_000, intervals: [500, 1_000] },
    )
    .toBe(1);
  await expect(notification).toContainText("2 ticket(s)");
});
