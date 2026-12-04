import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "./context/AuthContext";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";

vi.mock("./services/api", () => ({
  api: {
    get: vi.fn().mockRejectedValue(new Error("no session")),
    post: vi.fn(),
  },
  extractErrorMessage: (err: unknown) => (err instanceof Error ? err.message : "Error"),
}));

describe("TexVision AI Frontend", () => {
  it("renders landing page with textile inspection hero and pipeline sections", () => {
    render(
      <AuthProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </AuthProvider>
    );

    expect(screen.getByText(/Precision/i)).toBeInTheDocument();
    expect(screen.getByText(/Computer Vision/i)).toBeInTheDocument();
    expect(screen.getByText(/From Raw Fabric Swatch to Explainable Quality Decision/i)).toBeInTheDocument();
    expect(screen.getByAltText(/Industrial textile optical camera/i)).toBeInTheDocument();
  });

  it("supports quick role autofill on LoginPage", () => {
    render(
      <AuthProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </AuthProvider>
    );

    const inspectorBtn = screen.getByRole("button", { name: "Inspector" });
    fireEvent.click(inspectorBtn);
    const input = screen.getByPlaceholderText(/inspector or email/i) as HTMLInputElement;
    expect(input.value).toBe("inspector");
  });
});
