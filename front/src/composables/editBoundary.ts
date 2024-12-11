import { Resource } from "@/types";
import { computed, DefineProps, inject, provide, Ref, ref } from "vue";
import { createResource } from "frappe-ui";

const INJECTION_KEY_EDIT_BOUNDARY = Symbol("INJECTION_KEY_EDIT_BOUNDARY");

export function injectEditHandle(): HandleT {
  return inject(INJECTION_KEY_EDIT_BOUNDARY);
}

export function provideEditHandle(handle: HandleT) {
  provide(INJECTION_KEY_EDIT_BOUNDARY, handle);
  return handle;
}

export function useSetValueResource<T extends Record<string, any> = {}>(args: { handle?: HandleT, open?: Ref<boolean> } = {}) {
  const handle = args.handle ?? injectEditHandle();

  const res: Resource = createResource({
    url: "frappe.client.set_value",
    async onSuccess() {
      await handle.resource.fetch(undefined);
      if (args.open) {
        args.open.value = false;
      }
    },
  });

  const set = (values: T) => {
    return res.fetch({
      doctype: handle.doctype,
      name: handle.docname,
      fieldname: values,
    })
  }

  const loading = computed(() => {
    return res.loading || handle.resource?.loading;
  });

  return { handle, res, set, loading }
}

export function makeHandleFromProps(props: PropsT) {
  return {
    get editable() {
      return props.res.data?._perms?.write
    },
    get doctype() {
      return props.doctype || props.res?.data?.doctype;
    },
    get docname() {
      return props.name || props.res?.data?.name;
    },
    get resource() {
      return props.res;
    },
  }
}

type PropsT = DefineProps<{
  doctype?: string;
  name?: string;
  res: Resource;
}, never>

type HandleT = ReturnType<typeof makeHandleFromProps>
