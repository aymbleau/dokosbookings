import { computed, type ModelRef } from "vue";

export function mapModelForAutocomplete<T, R extends ModelRef<T>>(model: R) {
  return computed({
    get() {
      return model.value
    },
    set(val: T | null | { label: string, value: T }) {
      if (!val) {
        model.value = val as T
      } else if (typeof val == "object" && "value" in val) {
        model.value = val.value
      } else {
        model.value = val as T
      }
    },
  })
}