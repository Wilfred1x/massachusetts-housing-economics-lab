export type MaybeNumber = number | null;

export interface Municipality {
  geoid: string;
  name: string;
  namelsad: string;
  county_fips: string;
  county_name: string;
  median_gross_rent: MaybeNumber;
  median_gross_rent_moe: MaybeNumber;
  median_hh_income: MaybeNumber;
  median_hh_income_moe: MaybeNumber;
  median_renter_hh_income: MaybeNumber;
  median_renter_hh_income_moe: MaybeNumber;
  population: MaybeNumber;
  households: MaybeNumber;
  housing_units: MaybeNumber;
  renter_occupied: MaybeNumber;
  owner_occupied: MaybeNumber;
  rental_vacancy_rate: MaybeNumber;
  homeownership_rate: MaybeNumber;
  renter_share: MaybeNumber;
  rent_burden_30_rate: MaybeNumber;
  severe_rent_burden_50_rate: MaybeNumber;
  rent_to_income_renter: MaybeNumber;
  median_gross_rent_real: MaybeNumber;
  median_gross_rent_reliability: string | null;
  real_rent_growth: MaybeNumber;
  population_growth: MaybeNumber;
  housing_stock_growth: MaybeNumber;
  permits_per_1k_units_2024: MaybeNumber;
  permits_per_1k_units_2025: MaybeNumber;
  bps_2024_units_total_imputed: MaybeNumber;
  bps_2024_months_reported: MaybeNumber;
  bps_2025_units_total_imputed: MaybeNumber;
  median_gross_rent_earlier: MaybeNumber;
  median_hh_income_earlier: MaybeNumber;
  population_earlier: MaybeNumber;
  housing_units_earlier: MaybeNumber;
  [key: string]: string | number | null | undefined;
}

export interface LabBundle {
  meta: Record<string, string | number>;
  headline: Record<string, number | null>;
  municipalities: Municipality[];
  earlier: Array<Record<string, string | number | null>>;
  quality: Record<string, unknown>;
  analysis: Record<string, unknown>;
  simulator: Record<string, unknown>;
}
