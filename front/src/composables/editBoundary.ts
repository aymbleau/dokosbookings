import { Resource } from "@/types";
import { computed, DefineProps, inject, provide, reactive, Ref, ref, toRaw, watch } from "vue";
import { createResource } from "frappe-ui";
import { watchImmediate } from "@vueuse/core";

const INJECTION_KEY_EDIT_BOUNDARY = Symbol("INJECTION_KEY_EDIT_BOUNDARY");

export function injectEditHandle(): HandleT {
  return inject(INJECTION_KEY_EDIT_BOUNDARY);
}

export function provideEditHandle(handle: HandleT | PropsT) {
  if (!isHandle(handle)) {
    handle = makeHandleFromProps(handle);
  }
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
  const inEditMode = ref(false);
  const setValRes: Resource = createResource({
    url: "frappe.client.set_value",
    async onSuccess() {
      await handle.resource.reload();
      handle.reset();
    },
  });
  const handle = {
    updates: reactive({} as Record<string, any>),
    save() {
      handle.setValues(toRaw(handle.updates));
    },
    reset() {
      handle._reset();
      inEditMode.value = false;
    },
    setEditMode(editMode: boolean) {
      inEditMode.value = editMode;
    },
    setValues(values: {}) {
      return setValRes.fetch({
        doctype: handle.doctype,
        name: handle.docname,
        fieldname: values,
      });
    },
    _reset() {
      for (const key of Object.keys(handle.updates)) {
        delete handle.updates[key]
      }
      if (props.initialValues) {
        Object.assign(handle.updates, props.initialValues)
      }
    },
    get loading() {
      return props.res?.loading || setValRes.loading;
    },
    get inEditMode() {
      return inEditMode.value;
    },
    set inEditMode(v: boolean) {
      handle.setEditMode(v);
    },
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
    _isHandle: true,
  };
  watchImmediate(() => props.res?.data, () => handle.reset());
  return handle;
}

function isHandle(obj: HandleT | any): obj is HandleT {
  if (obj?._isHandle) {
    return true;
  } else {
    return false;
  }
}

type PropsT = DefineProps<{
  doctype?: string;
  initialValues?: {};
  name?: string;
  res: Resource;
}, never>

type HandleT = ReturnType<typeof makeHandleFromProps>
