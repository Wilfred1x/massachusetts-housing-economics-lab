import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import AboutPage from "../pages/AboutPage";
import { Layout } from "../components/Layout";

describe("About page", () => {
  it("shows the author and the required disclosure sentence", () => {
    render(
      <MemoryRouter>
        <Layout>
          <AboutPage />
        </Layout>
      </MemoryRouter>,
    );
    expect(screen.getAllByText(/Wilfred Assolloh/).length).toBeGreaterThan(0);
    expect(
      screen.getByText(
        "AI-assisted tools were used during project development, including programming, debugging, statistical implementation, cross-checking numerical results, and document preparation.",
      ),
    ).toBeInTheDocument();
  });
});
