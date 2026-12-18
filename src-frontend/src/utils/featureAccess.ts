// Feature-flag gating for menu links, routes and dashboard card links.
//
// A page with a featureEnabledFlag is hidden while that flag is off. A page can
// set staffBypassesFlag to keep it for staff anyway: the flag then only switches
// the page off for members. Last Seen and Recent Swipes do this, because their
// APIs still let staff in when ENABLE_LAST_SEEN_PAGE / ENABLE_RECENT_SWIPES_PAGE
// are off.

export type FlaggedPage = {
  featureEnabledFlag?: string;
  staffBypassesFlag?: boolean;
};

export type FeatureViewer =
  | {
      permissions?: { staff?: boolean };
    }
  | null
  | undefined;

export type Features = { [flag: string]: unknown };

export function staffBypasses(
  page: FlaggedPage,
  viewer: FeatureViewer
): boolean {
  return page.staffBypassesFlag === true && viewer?.permissions?.staff === true;
}

// Whether the viewer may see the page as far as its feature flag goes. A flag
// the config hasn't loaded yet counts as off.
export function featureAllows(
  page: FlaggedPage,
  features: Features,
  viewer: FeatureViewer
): boolean {
  return (
    !page.featureEnabledFlag ||
    !!features[page.featureEnabledFlag] ||
    staffBypasses(page, viewer)
  );
}

// Whether the route guard should turn the viewer away. Only routes that opt
// in with staffBypassesFlag are checked here: their APIs refuse members, so
// the guard sends members to a 403 page instead of a page that can't load.
// Other flagged routes are left to their own APIs, as before. So is every
// route while the config hasn't loaded: the guard falls through when
// /api/config/ fails, and a flag it never received isn't a flag that's off.
export function routeBlockedByFeature(
  meta: FlaggedPage,
  features: Features,
  viewer: FeatureViewer
): boolean {
  return (
    meta.staffBypassesFlag === true &&
    Object.keys(features).length > 0 &&
    !featureAllows(meta, features, viewer)
  );
}
