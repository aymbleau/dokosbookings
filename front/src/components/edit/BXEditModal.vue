<script setup lang="ts">
import { injectEditHandle } from "@/composables/editBoundary";
import BXEditButton from "./BXEditButton.vue";
import { Dialog as FDialog } from "frappe-ui";
import BXSaveButton from "./BXSaveButton.vue";
import BXCancelButton from "./BXCancelButton.vue";
import BXEditBoundary from "./BXEditBoundary.vue";
import { BInput } from "@/dokos-ui";

defineProps<{
  fieldname: string;
  label: string;
  res: any;
  title: string;
  value: string;
}>();
</script>

<template>
  <BXEditBoundary :res="res" :initialValues="{ [fieldname]: value }">
    <template #default="{ handle }">
      <BXEditButton>
        {{ title }}
      </BXEditButton>
      <FDialog
        v-model="handle.inEditMode"
        :options="{ title }"
      >
        <template #body-content>
          <div class="space-y-4">
            <BInput
              :label="label"
              v-model="handle.updates[fieldname]"
            />
            <div class="flex gap-2">
              <BXCancelButton />
              <BXSaveButton />
            </div>
          </div>
        </template>
      </FDialog>
    </template>
  </BXEditBoundary>
</template>
