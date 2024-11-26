import { createResource } from "frappe-ui";
import { credit_type_t, Resource } from "@/types";


export function useCreditBalanceRes() {
  const res: Resource<Record<string, number>> = createResource({
    auto: true,
    cache: "bookings.ui.api.get_credit_balance",
    url: "bookings.ui.api.get_credit_balance",
  });
  return res;
}


export function useCreditTypesRes() {
  const res: Resource<Record<string, credit_type_t>> = createResource({
    auto: true,
    cache: "bookings.ui.api.get_credit_types",
    url: "bookings.ui.api.get_credit_types",
  });
  return res;
}
