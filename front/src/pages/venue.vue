<script setup lang="ts">
import { useMulticompany } from "@/composables/settings";
import { BButton, BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import { createResource } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";

// Multi-company mode: the venue decides which company invoices the bookings.
// It must be chosen before any booking action (see the router guard).
const route = useRoute();
const multicompany = useMulticompany();

const venues = computed(() => multicompany.value.venues || []);
const selected = ref<string>("");
const error = ref<string>("");

watch(
  () => multicompany.value.current_venue?.name,
  (name) => {
    if (name && !selected.value) selected.value = name;
  },
  { immediate: true },
);

const selectRes = createResource({ url: "bookings.ui.api.select_venue" });

function redirectTarget(): string {
  const target = route.query.redirect;
  // Only same-app paths: never redirect to another site.
  if (
    typeof target === "string" &&
    target.startsWith("/") &&
    !target.startsWith("//") &&
    !target.startsWith("/venue")
  ) {
    return target;
  }
  return "/";
}

async function submit() {
  error.value = "";
  if (!selected.value) {
    error.value = __("Please choose a venue.");
    return;
  }
  try {
    await selectRes.submit({ venue: selected.value });
  } catch (e: any) {
    error.value = e?.messages?.[0] || __("This venue is not available. Please choose another one.");
    return;
  }
  // Full reload: the catalogue, prices and cart all depend on the venue's company.
  location.assign("/bookings-ui" + redirectTarget());
}
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('Choose a venue')" />

      <p class="mb-4">
        {{ __("Choose the venue for your booking. Resources, prices and invoicing depend on the venue.") }}
      </p>

      <p v-if="!venues.length" class="opacity-70">{{ __("No venue is available.") }}</p>

      <form v-else novalidate @submit.prevent="submit">
        <fieldset
          :aria-describedby="error ? 'venue-error' : undefined"
          :aria-invalid="error ? 'true' : undefined"
        >
          <legend class="mb-2 font-semibold">{{ __("Venue") }}</legend>
          <ul class="grid gap-2 md:grid-cols-2">
            <li v-for="venue in venues" :key="venue.name">
              <label
                :for="`venue-${venue.name}`"
                class="flex h-full cursor-pointer items-start gap-3 rounded-md border p-3 focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-blue-500"
                :class="selected === venue.name ? 'border-[var(--theme-primary,#37f)] border-2' : 'border-gray-300'"
              >
                <input
                  :id="`venue-${venue.name}`"
                  v-model="selected"
                  class="mt-1"
                  type="radio"
                  name="venue"
                  :value="venue.name"
                  :aria-describedby="`venue-${venue.name}-details`"
                />
                <span>
                  <span class="block font-semibold">{{ venue.label }}</span>
                  <span :id="`venue-${venue.name}-details`" class="block text-sm text-gray-700">
                    <span v-if="venue.address" class="block">{{ venue.address }}</span>
                    <span v-if="venues.some((v) => v.company !== venue.company)" class="block">
                      {{ __("Invoiced by {0}", [venue.company_label || venue.company]) }}
                    </span>
                  </span>
                </span>
              </label>
            </li>
          </ul>
        </fieldset>

        <p
          id="venue-error"
          class="mt-2 text-sm font-semibold text-red-700"
          role="alert"
        >
          {{ error }}
        </p>

        <div class="mt-4 flex">
          <BButton
            class="ml-auto"
            theme="primary"
            trailing-icon="arrow-right"
            :loading="selectRes.loading"
            :disabled="selectRes.loading"
            @click="submit"
          >
            {{ __("Continue") }}
          </BButton>
        </div>
      </form>
    </BLayoutPage>
  </BLayout>
</template>
