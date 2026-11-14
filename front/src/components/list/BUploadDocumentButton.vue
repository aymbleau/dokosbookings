<script setup lang="ts">
import { ymd } from "@/composables/datetime";
import { BButton, BInput } from "@/dokos-ui";
import { Dialog as FDialog, createResource } from "frappe-ui";
import { ref, watch, computed } from "vue";
import BDocumentUploader from "../BDocumentUploader.vue";

const emits = defineEmits(["done"]);
const props = defineProps({ row: Object })

const modal = ref(false);


const file_name = ref("")
const file_url = ref("")
const loaded = ref(false);
const documentDateDate = ref(new Date());

const documentDate = computed<string>({
  get() {
    return ymd(documentDateDate.value);
  },
  set(v: string) {
    documentDateDate.value = new Date(v);
  },
});


// Optional: left empty, the expiration rule of the document type sets it
const expirationDate = ref("");

const res = createResource({
  url: "bookings.ui.api.create_document",
  makeParams() {
    return {
      template: props.row.template_title,
      file_url: file_url.value,
      document_date: documentDate.value,
      expiration_date: expirationDate.value || null,
    };
  },
});

watch(file_name, () => {
  if (file_name.value) {
    modal.value = true;
  }
});

const display_modal = (res) => {
  file_name.value = res.name;
  file_url.value = res.file_url;
  expirationDate.value = "";
}

async function upload() {
  await res.fetch();
  modal.value = false;
  emits("done");
}
</script>

<template>
  <BDocumentUploader @file-success="display_modal"/>
  <FDialog v-model="modal" :options="{ title: __('Upload this document?'), size: '2xl' }">
    <template #body-content>
      <p class="mb-5">
        <BInput
          :label="__('Your document date')"
          v-model="documentDate"
          type="date"
          required
        />
      </p>
      <div class="mb-5">
        <BInput
          :label="__('Expiration date (optional)')"
          v-model="expirationDate"
          type="date"
          :min="documentDate"
          aria-describedby="document-expiration-help"
        />
        <span id="document-expiration-help" class="block mt-1 text-sm text-gray-600">
          {{ __("Leave empty if the document does not expire or if its expiration date is computed automatically.") }}
        </span>
      </div>
      <iframe
            v-show="file_url && loaded"
            class="rounded-sm w-full h-[70vh]"
            @load="loaded = true"
            :src="file_url"
            loading="eager"
          />
      <div class="flex justify-end gap-2 mt-5">
        <BButton :disabled="res.loading" variant="soft" @click="modal = false">
          {{ __("Cancel") }}
        </BButton>
        <BButton
          :loading="res.loading"
          leading-icon="file-minus"
          theme="green"
          @click="upload"
        >
          {{ __("Upload my document") }}
        </BButton>
      </div>
    </template>
  </FDialog>
</template>
