<script setup lang="ts">
import { groupedByForDropdown } from "@/composables/groupedBy";
import { mapModelForAutocomplete } from "@/composables/mapModel";
import { BAlert, BAvatar, BButton, BHeader, BHeader2, BLayoutGrid } from "@/dokos-ui";
import { booking_resource_t, Resource, website_item_t } from "@/types";
import { useTitle } from "@vueuse/core";
import { createResource, Autocomplete as FAutocomplete } from "frappe-ui";
import { computed, reactive, watch } from "vue";
import BResourceBookingPicker from "./BResourceBookingPicker.vue";
import BResourcePrice from "./BResourcePrice.vue";
import BResourcePriceDisplay from "./BResourcePriceDisplay.vue";
import BResourceBadge from "@/components/BResourceBadge.vue";
import { getSessionUserInfo } from "@/composables/session";
import { getUomToAutoSelect } from "@/composables/uom";

const vResourceId = defineModel("resource", { default: "" });
const vSelectedUom = defineModel("uom", { default: "" });
const vFilterStartDate = defineModel("filterStartDate", {
  default: new Date(),
});

const userInfo = getSessionUserInfo()

const res = reactive({
  resources: createResource({
    auto: true,
    cache: "bookings.ui.api.list_resources",
    url: "bookings.ui.api.list_resources",
  }) as Resource<(website_item_t & { resource: booking_resource_t })[]>,
  resource: null as Resource<booking_resource_t> | null,
});

const resourceAsOption = computed(() => {
  const r = resource.value;
  if (r) {
    return {
      value: r.route,
      label: r.website_item_data.web_item_name,
      image: r.website_item_data.website_image,
      group: r.item_group,
    };
  } else {
    return {
      value: vResourceId.value,
      label: vResourceId.value,
    };
  }
});
const resources = computed(() => {
  if (res.resources?.data?.length) {
    return res.resources?.data?.map((x) => ({
      value: x.route,
      label: x.web_item_name,
      image: x.website_image,
      group: x.item_group,
    }));
  }
  return [resourceAsOption.value];
});
const resource = computed(() => res.resource?.data);

watch(
  vResourceId,
  (id) => {
    if (!id) {
      res.resource = null;
      return;
    }
    res.resource = createResource({
      auto: true,
      cache: `booking:resource:${id}`,
      url: "bookings.ui.api.get_resource",
      params: {
        route: id,
      },
    });
  },
  { immediate: true },
);

const vAutocompleteValue = mapModelForAutocomplete(vResourceId);

const price = computed(() => {
  if (!resource.value) return;
  for (const p of resource.value.prices) {
    if (p.from_uom == vSelectedUom.value) {
      return p;
    }
  }
});

watch(price, () => {
  if (!price.value && vSelectedUom.value) {
    vSelectedUom.value = null
  }
})

const missing_badges = computed(() => {
  const required_badges = res.resource?.data?.badges;
  return required_badges?.filter(badge => {
    if (!userInfo?.data?.badges.includes(badge.name)) {
      return badge
    }
  }) ?? [];
})

// Skip the price step when the resource has one price only.
watch(
  () => [resource.value?.prices, vSelectedUom.value, missing_badges.value.length] as const,
  ([prices, selectedUom, nMissingBadges]) => {
    if (nMissingBadges) return;
    const uom = getUomToAutoSelect(prices, selectedUom);
    if (uom) {
      vSelectedUom.value = uom;
    }
  },
  { immediate: true },
);
const hasSeveralPrices = computed(() => (resource.value?.prices?.length ?? 0) > 1);

const title1 = computed(() => resource.value?.website_item_data?.web_item_name);
const title2 = computed(() => resource.value?.name);
const title = computed(() => title1.value || title2.value);
useTitle(computed(() => __("Book") + " - " + title.value));
</script>

<template>
  <BHeader :title="__('Book')" />

  <section>
    <BHeader2 v-if="vAutocompleteValue" class="mb-1">
      {{ __("Resource") }}
    </BHeader2>
    <BHeader2 v-else class="mb-1"> {{ __("Select a resource to book") }} </BHeader2>

    <div class="">
      <FAutocomplete
        v-model="vAutocompleteValue"
        type="select"
        :label="__('Selected resource')"
        :options="groupedByForDropdown(resources, (x) => x.group || '')"
        placeholder=""
        class="max-w-[400px]"
      >
        <template #prefix>
          <BAvatar
            v-if="vAutocompleteValue"
            size="xs"
            :label="resourceAsOption.label"
            :image="resourceAsOption.image"
            class="mr-2"
          />
          <span v-else class="truncate text-sm font-medium opacity-75 self-start w-full">
            {{ __("Click here to select a room, machine, …") }}
          </span>
        </template>
        <template #item-prefix="{ option }">
          <BAvatar size="xs" :label="option.label" :image="option.image" />
        </template>
      </FAutocomplete>
      <!-- <div class="max-h-[300px] max-w-[300px]">
        <BResourceCard :itm="resource.website_item_data" />
      </div> -->
    </div>
  </section>

  <section v-if="resource">
    <div v-if="price" class="space-y-2">
      <BHeader2> {{ __("Price", null, "Booking rate") }} </BHeader2>
      <div
        class="flex flex-wrap flex-row-reverse justify-end items-center gap-3"
      >
        <BResourcePriceDisplay class="h-9" :price="price" />
        <BButton
          v-if="hasSeveralPrices"
          class="shrink-0"
          size="md"
          theme="black"
          variant="solid"
          @click="vSelectedUom = null"
        >
          {{ __("Change price") }}
        </BButton>
      </div>
    </div>
    <div v-else-if="missing_badges.length">
      <BHeader2> {{ __("You are not allowed to book this resource") }} </BHeader2>
      <div>{{ __("You are missing the following badges:") }}</div>
      <BLayoutGrid>
        <BResourceBadge
          v-for="badge in missing_badges"
          v-bind="badge"
        />
      </BLayoutGrid>
    </div>
    <div v-else-if="resource.prices?.length" class="flex flex-col gap-2">
      <BHeader2> {{ __("Choose a price") }} </BHeader2>
      <BLayoutGrid>
        <BResourcePrice
          :selected="vSelectedUom == p.from_uom"
          @click="vSelectedUom = p.from_uom"
          v-for="p in resource.prices"
          :price="p"
        />
      </BLayoutGrid>
    </div>
    <BAlert v-else icon="info" theme="gray">
      {{ __("This resource is not yet available for booking.") }}
    </BAlert>

    <br />

    <template v-if="vSelectedUom">
      <BResourceBookingPicker
        v-model:dateRangeStart="vFilterStartDate"
        v-model:uom="vSelectedUom"
        :resource="resource"
      />
    </template>
  </section>
</template>
