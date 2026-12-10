/* henkia: unit tests for the Henkia SSO login decisions. */

import { afterEach, describe, expect, it, vi } from "vitest";

import { henkiaSsoRedirectUrl, loginAlertMessage } from "./henkiaSso";

vi.mock("@/components/networking", () => ({
  getProxyBaseUrl: () => "https://gate.example.com",
}));

const returnUrl = vi.hoisted(() => ({ value: null as string | null }));

vi.mock("@/utils/returnUrlUtils", () => ({
  getReturnUrl: () => returnUrl.value,
  isValidReturnUrl: (url: string | null) => url === "/ui/teams",
}));

afterEach(() => {
  vi.unstubAllEnvs();
  returnUrl.value = null;
});

describe("henkiaSsoRedirectUrl", () => {
  it("returns null when the Henkia SSO login path is not configured", () => {
    expect(henkiaSsoRedirectUrl(new URLSearchParams())).toBeNull();
  });

  it("redirects to the configured SSO entry on the proxy when configured", () => {
    vi.stubEnv("NEXT_PUBLIC_HENKIA_SSO_LOGIN_PATH", "/henkia/sso/login");

    expect(henkiaSsoRedirectUrl(new URLSearchParams())).toBe("https://gate.example.com/henkia/sso/login");
  });

  it("carries a valid return_to through to the SSO entry", () => {
    vi.stubEnv("NEXT_PUBLIC_HENKIA_SSO_LOGIN_PATH", "/henkia/sso/login");
    returnUrl.value = "/ui/teams";

    expect(henkiaSsoRedirectUrl(new URLSearchParams())).toBe(
      "https://gate.example.com/henkia/sso/login?return_to=%2Fui%2Fteams",
    );
  });

  it("drops an invalid return_to instead of forwarding it", () => {
    vi.stubEnv("NEXT_PUBLIC_HENKIA_SSO_LOGIN_PATH", "/henkia/sso/login");
    returnUrl.value = "https://evil.example.com";

    expect(henkiaSsoRedirectUrl(new URLSearchParams())).toBe("https://gate.example.com/henkia/sso/login");
  });

  it("stays on the form when the SSO flow bounced back with an error, to avoid a redirect loop", () => {
    vi.stubEnv("NEXT_PUBLIC_HENKIA_SSO_LOGIN_PATH", "/henkia/sso/login");

    expect(henkiaSsoRedirectUrl(new URLSearchParams("sso_error=sign_in_failed"))).toBeNull();
  });
});

describe("loginAlertMessage", () => {
  it("shows nothing when there is neither a login error nor an SSO error", () => {
    expect(loginAlertMessage(null, null, "SSO")).toBeNull();
  });

  it("shows the login error as-is", () => {
    expect(loginAlertMessage("Invalid credentials", null, "SSO")).toBe("Invalid credentials");
  });

  it("labels an SSO error with the SSO label when there is no login error", () => {
    expect(loginAlertMessage(null, "sign_in_failed", "SSO")).toBe("SSO: sign_in_failed");
  });

  it("prefers the login error over the SSO error when both are present", () => {
    expect(loginAlertMessage("Invalid credentials", "sign_in_failed", "SSO")).toBe("Invalid credentials");
  });
});
