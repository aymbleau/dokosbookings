<script setup lang="ts">
import { BHeader2, BIcon } from "@/dokos-ui";
import { event_attachment_t } from "@/types";

defineProps<{
  attachments: event_attachment_t[];
}>();
</script>

<template>
  <section v-if="attachments.length" aria-labelledby="event-attachments-title">
    <BHeader2 id="event-attachments-title">{{ __("Attachments") }}</BHeader2>
    <ul class="flex flex-col gap-2">
      <li v-for="file in attachments" :key="file.name">
        <a
          :href="file.file_url"
          target="_blank"
          rel="noopener"
          download
          class="inline-flex items-center gap-2 rounded text-blue-700 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-500"
        >
          <BIcon name="paperclip" size="size-4" aria-hidden="true" />
          <span>{{ file.file_name || file.file_url }}</span>
        </a>
      </li>
    </ul>
  </section>
</template>
