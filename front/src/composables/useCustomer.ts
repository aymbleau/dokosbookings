import { useLocalStorage } from "@vueuse/core";
import { createResource } from "frappe-ui";
import { computed, watch } from "vue";
import { refreshCart } from "./useCart";

const selectedCustomer = useLocalStorage("bookings-selected-customer", "")
const res = createResource({
  url: "bookings.ui.get_customers"
});

export function useSelectedCustomer() {
  return selectedCustomer
}

export function setSelectedCustomer(val: string) {
  selectedCustomer.value = val
  refreshCart()
}

export function useAvailableCustomers() {
  res.fetch()
  return computed(() => {
    return (res.data || []) as string[];
  });
}

watch(() => res.data, () => {
  if (!res.data?.length) return;

  if (!selectedCustomer.value) {
    selectedCustomer.value = res.data[0]
  } else if (!res.data.includes(selectedCustomer.value)) {
    selectedCustomer.value = res.data[0]
  }
})
