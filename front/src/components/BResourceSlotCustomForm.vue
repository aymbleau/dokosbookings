<script setup lang="ts">
import { booking_custom_form_t } from "@/composables/useBookingCustomForm";
import { BAlert, BInput } from "@/dokos-ui";
import BCheckbox from "@/dokos-ui/components/inputs/BCheckbox.vue";

defineProps<{ customForm: booking_custom_form_t }>();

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
      Merci de remplir le formulaire avant de réserver.
    </BAlert>
  </template>
</template>
