<script setup lang="ts">
import { booking_custom_form_t } from "@/composables/useBookingCustomForm";
import { BAlert, BInput } from "@/dokos-ui";
import BCheckbox from "@/dokos-ui/components/inputs/BCheckbox.vue";
import { watchImmediate } from "@vueuse/core";

const props = defineProps<{ customForm: booking_custom_form_t }>();

function basicInputSetup(df: booking_custom_form_t["fields"][number]) {
  if (df.fieldtype == "Select") {
    return {
      type: "select",
      options: String(df.options)
        .split("\n")
        .map((label) => ({ label, value: label })),
    } as const;
  } else if (df.fieldtype == "Text Editor") {
    return { type: "texteditor" } as const;
  } else if (
    df.fieldtype == "Text" ||
    df.fieldtype == "Long Text" ||
    df.fieldtype == "Small Text"
  ) {
    return { type: "textarea" } as const;
  } else if (df.fieldtype == "Currency") {
    return { type: "number" } as const;
  } else if (df.fieldtype == "Float") {
    return { type: "number" } as const;
  } else if (df.fieldtype == "Int") {
    return { type: "number", step: 1 } as const;
  } else {
    return { type: "text" } as const;
  }
}

watchImmediate(
  () => props.customForm.enabled && props.customForm.fields,
  (e) => {
    if (!e) return;

    for (const df of props.customForm.fields) {
      const key = `bookings-ui:resourceCustomForm:${df.fieldname}`;
      const serialized = localStorage.getItem(key);
      if (serialized) {
        try {
          const value = JSON.parse(serialized);
          props.customForm.values[df.fieldname] = value;
        } catch (e) {
          // pass
        }
      }
    }
  },
);

watchImmediate(
  () => Object.entries(props.customForm.values),
  () => {
    for (const df of props.customForm.fields) {
      const key = `bookings-ui:resourceCustomForm:${df.fieldname}`;
      const value = props.customForm.values[df.fieldname];
      if (value == null) {
        localStorage.removeItem(key);
      } else {
        localStorage.setItem(key, JSON.stringify(value));
      }
    }
  },
);
</script>

<template>
  <template v-if="customForm.enabled">
    <template v-for="df in customForm.fields">
      <div class="flex" v-if="df.fieldtype == 'Check'">
        <BCheckbox
          v-model="customForm.values[df.fieldname]"
          :label="df.label"
          :required="!!df.reqd"
        />
      </div>
      <BInput
        v-else
        v-model="customForm.values[df.fieldname]"
        v-bind="basicInputSetup(df)"
        :label="df.label"
        :required="!!df.reqd"
      />
    </template>

    <BAlert v-if="!customForm.valid">
      {{ __("Please fill in the form before booking.") }}
    </BAlert>
  </template>
</template>
