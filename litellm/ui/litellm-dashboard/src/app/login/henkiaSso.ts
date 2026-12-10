/* henkia: client-side decisions for the Henkia SSO login, kept out of the page component so they can
   be unit-tested directly. When NEXT_PUBLIC_HENKIA_SSO_LOGIN_PATH is set (by the Henkia build), the
   dashboard login is the company's SSO; unset leaves stock behavior untouched. */

import { getProxyBaseUrl } from "@/components/networking";
import { getReturnUrl, isValidReturnUrl } from "@/utils/returnUrlUtils";

const henkiaSsoLoginPath = (): string | undefined => process.env.NEXT_PUBLIC_HENKIA_SSO_LOGIN_PATH || undefined;

/**
 * The Henkia SSO entry URL to redirect an unauthenticated visitor to, or null to stay on the form.
 * Null when the fork is not Henkia-branded, or when the SSO flow bounced back with an error, so a
 * failed sign-in shows the message instead of looping straight back to Keycloak.
 */
export function henkiaSsoRedirectUrl(params: URLSearchParams): string | null {
  const loginPath = henkiaSsoLoginPath();
  if (!loginPath || params.get("sso_error")) {
    return null;
  }
  const returnUrl = getReturnUrl();
  const query = returnUrl && isValidReturnUrl(returnUrl) ? `?return_to=${encodeURIComponent(returnUrl)}` : "";
  return `${getProxyBaseUrl()}${loginPath}${query}`;
}

/** The one error line the login form shows, from a login error or an SSO sign-in failure. */
export function loginAlertMessage(error: string | null, ssoError: string | null, ssoLabel: string): string | null {
  return error ?? (ssoError ? `${ssoLabel}: ${ssoError}` : null);
}
