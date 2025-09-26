import { booking_resource_t } from "@/types";
import type { Ref } from "vue";
import { reactive, watch } from "vue";

export function useBookingCustomForm(bookingResource: Ref<booking_resource_t>) {
  const customForm = {
    _values: reactive({}),
    get values() {
      return customForm._values;
    },
    set values(v) {
      customForm._values = v;
    },
    get fields() {
      return bookingResource.value?.custom_fields || [];
    },
    get enabled() {
      return !!customForm.fields?.length;
    },
    get valid() {
      if (!customForm.enabled) {
        return true;
      }
      return customForm.fields.every((df) => {
        if (!df.reqd) return true;
        const val = customForm.values[df.fieldname];
        return val !== undefined && val !== null && val !== "";
      });
    },
  };
  watch(bookingResource, () => {
    for (const key in customForm._values) {
      delete customForm._values[key];
    }
  });
  return customForm;
}

export type booking_custom_form_t = ReturnType<typeof useBookingCustomForm>
