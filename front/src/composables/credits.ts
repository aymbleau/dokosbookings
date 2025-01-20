import { createResource } from "frappe-ui";
import { credit_type_t, Resource } from "@/types";
import { watch } from "vue";
import { useSelectedCustomer } from "./useCustomer";


const _creditBalanceRes: Resource<Record<string, number>> = createResource({
  cache: "bookings.ui.api.get_credit_balance",
  url: "bookings.ui.api.get_credit_balance",
});


const _creditTypesRes: Resource<Record<string, credit_type_t>> = createResource({
  cache: "bookings.ui.api.get_credit_types",
  url: "bookings.ui.api.get_credit_types",
});

export function useCreditBalanceRes() {
  _creditBalanceRes.reload();
  return _creditBalanceRes;
}


export function useCreditTypesRes() {
  _creditTypesRes.reload();
  return _creditTypesRes;
}


watch(useSelectedCustomer(), () => {
  _creditBalanceRes.reload();
  _creditTypesRes.reload();
})
