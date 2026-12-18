import { describe, it, expect } from 'vitest';
import {
  featureAllows,
  routeBlockedByFeature,
  staffBypasses,
} from './featureAccess';

const member = { permissions: { staff: false } };
const staff = { permissions: { staff: true } };

// Last Seen and Recent Swipes, as pageAndRouteConfig lists them.
const lastSeen = {
  featureEnabledFlag: 'enableLastSeenPage',
  staffBypassesFlag: true,
};
const recentSwipes = {
  featureEnabledFlag: 'enableRecentSwipesPage',
  staffBypassesFlag: true,
};
// A flagged page without the opt-in, such as Stats.
const stats = { featureEnabledFlag: 'enableStatsPage' };

describe('featureAllows', () => {
  it('shows a page that has no feature flag to everyone', () => {
    expect(featureAllows({}, {}, null)).toBe(true);
    expect(featureAllows({}, {}, member)).toBe(true);
  });

  it.each([
    ['Last Seen', lastSeen],
    ['Recent Swipes', recentSwipes],
  ])('shows %s to members and staff while its flag is on', (_, page) => {
    const features = { [page.featureEnabledFlag]: true };

    expect(featureAllows(page, features, member)).toBe(true);
    expect(featureAllows(page, features, staff)).toBe(true);
  });

  it.each([
    ['Last Seen', lastSeen],
    ['Recent Swipes', recentSwipes],
  ])('hides %s from members but not staff once its flag is off', (_, page) => {
    const features = { [page.featureEnabledFlag]: false };

    expect(featureAllows(page, features, member)).toBe(false);
    expect(featureAllows(page, features, staff)).toBe(true);
  });

  it('treats flags the config has not loaded yet as off', () => {
    expect(featureAllows(lastSeen, {}, member)).toBe(false);
    expect(featureAllows(lastSeen, {}, staff)).toBe(true);
  });

  it('hides a page whose flag is off from someone with no profile yet', () => {
    expect(featureAllows(lastSeen, {}, null)).toBe(false);
    expect(featureAllows(lastSeen, {}, undefined)).toBe(false);
    expect(featureAllows(lastSeen, {}, {})).toBe(false);
  });

  it('hides a switched-off page from staff too unless it opts in', () => {
    const features = { enableStatsPage: false };

    expect(featureAllows(stats, features, member)).toBe(false);
    expect(featureAllows(stats, features, staff)).toBe(false);
  });
});

describe('staffBypasses', () => {
  it('lets only staff past a page that opts in', () => {
    expect(staffBypasses(lastSeen, staff)).toBe(true);
    expect(staffBypasses(lastSeen, member)).toBe(false);
    expect(staffBypasses(lastSeen, null)).toBe(false);
    expect(staffBypasses(stats, staff)).toBe(false);
  });
});

describe('routeBlockedByFeature', () => {
  it('keeps members off Last Seen once its flag is off and lets staff in', () => {
    const features = { enableLastSeenPage: false };

    expect(routeBlockedByFeature(lastSeen, features, member)).toBe(true);
    expect(routeBlockedByFeature(lastSeen, features, null)).toBe(true);
    expect(routeBlockedByFeature(lastSeen, features, staff)).toBe(false);
  });

  it('lets members onto Last Seen while its flag is on', () => {
    const features = { enableLastSeenPage: true };

    expect(routeBlockedByFeature(lastSeen, features, member)).toBe(false);
  });

  it('leaves the route to its API while the config has not loaded', () => {
    // The guard falls through when /api/config/ fails, so an empty features
    // object must not read as "switched off".
    expect(routeBlockedByFeature(lastSeen, {}, member)).toBe(false);
    expect(routeBlockedByFeature(recentSwipes, {}, null)).toBe(false);
  });

  it('checks the flag once any of the config has loaded', () => {
    const features = { enableStatsPage: true };

    expect(routeBlockedByFeature(lastSeen, features, member)).toBe(true);
    expect(routeBlockedByFeature(lastSeen, features, staff)).toBe(false);
  });

  it('leaves routes that do not opt in to their own API', () => {
    expect(
      routeBlockedByFeature(stats, { enableStatsPage: false }, member)
    ).toBe(false);
    expect(routeBlockedByFeature({}, {}, member)).toBe(false);
  });
});
