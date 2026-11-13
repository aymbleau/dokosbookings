<script setup lang="ts">
import { useResource } from "@/composables/resource";
import { BAlert, BButton, BHeader, BHeaderActions, BLayout, BLayoutPage } from "@/dokos-ui";
import { computed, ref } from "vue";

const props = defineProps<{ id: string }>();
const loaded = ref(false);

const { data: doc } = useResource(
  "bookings.ui.api.get_document",
  computed(() => ({
    name: props.id,
  })),
);
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="doc?.booking_document_template || __('My document')">
        <BHeaderActions>
          <!-- <BButton
            v-if="!pending && doc?.print_url"
            :href="doc.print_url"
            theme="blue"
            leading-icon="download"
            variant="soft"
          >
            Télécharger
          </BButton> -->
        </BHeaderActions>
      </BHeader>
      <main>
        <template v-if="doc?.file">
          <BAlert v-if="!loaded" icon="loader.motion-safe:animate-spin">
            {{ __("Loading the document…") }}
          </BAlert>
          <iframe
            v-show="loaded"
            class="rounded-sm w-full h-[70vh]"
            @load="loaded = true"
            :src="doc.file"
            loading="eager"
          />
        </template>
      </main>
    </BLayoutPage>
  </BLayout>
</template>

