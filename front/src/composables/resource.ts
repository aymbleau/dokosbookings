import { Resource } from "@/types";
import { watchImmediate } from "@vueuse/core";
import { createResource } from "frappe-ui";
import { computed, Ref } from "vue";

export function useResource<Data extends any, Params = {}>(url: string, params: Ref<Params>) {
  const res: Resource<Data> = createResource({ url });
  const data = computed(() => res.data);
  watchImmediate(params, (p) => res.fetch(p));
  return { res, data };
}
