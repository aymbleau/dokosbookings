import { Resource } from "@/types";
import { watchImmediate } from "@vueuse/core";
import { createResource } from "frappe-ui";
import { computed, isRef, MaybeRef, ref, Ref, unref, watch } from "vue";

export function useResource<Data extends any, Params = {}>(url: string, params: Ref<Params>) {
  const res: Resource<Data> = createResource({ url });
  const data = computed(() => res.data);
  watchImmediate(params, (p) => res.fetch(p));
  return { res, data };
}

const _resCache = {};
export function useCachedResource<Data extends any, Params = {}>(url: string, params?: MaybeRef<Params>) {
  const _create = (params: Params) => {
    const cacheKey = JSON.stringify(params ? [url, params] : url);
    const r = _resCache[cacheKey] ??= createResource({
      url,
      cache: cacheKey,
      params: params,
      auto: false,
    });
    if (!r.loading && !r.fetched) {
      r.fetch();
    }
    return r;
  }
  const res = ref<Resource<Data>>(_create(unref(params)));
  if (params && isRef(params)) {
    watch(params, (p) => {
      res.value = _create(p);
    });
  }
  const data = computed(() => res.value.data);
  return { res, data };
}
