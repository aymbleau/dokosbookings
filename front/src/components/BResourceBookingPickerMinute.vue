<script setup lang="ts">
import { addDays, midnight, ymd } from "@/composables/datetime";
import { isGuest } from "@/composables/session";
import { hasPermission } from "@/composables/usePermissions";
import { refreshCart, useCart } from "@/composables/useCart";
import { useCredits } from "@/composables/useCredits";
import { booking_resource_slot_t, booking_resource_t, Resource } from "@/types";
import { BDatePicker, BLayoutGrid } from "@/dokos-ui";
import { createResource } from "frappe-ui";
import { computed, watch, ref } from "vue";
import BRoughNotation from "./BRoughNotation.vue";
import BSpinner from "./BSpinner.vue";
import BFeatureWall from "./util/BFeatureWall.vue";
import BResourceSlot from "./BResourceSlot.vue";
import BFormattedDate from "./BFormattedDate.vue";

const props = defineProps<{ resource: booking_resource_t }>();
const uom = defineModel<string>("uom");
const quantity = defineModel<number>("quantity", { default: 1 });
const dateRangeStart = defineModel<Date>("dateRangeStart", {
  default: () => new Date(),
  required: false,
});
const dateRangeEnd = computed(() => dateRangeStart.value);

const slotsRes: Resource<booking_resource_slot_t[]> = createResource({
  url: "bookings.ui.api.get_availabilities_for_cart",
});
const slots = computed(() => {
  const slots = slotsRes.data ?? [];
  slots.sort((a, b) => a.start.localeCompare(b.start));
  return slots;
});

const params = computed(() => {
  if (!dateRangeStart.value) {
    return false;
  }
  return {
    start: ymd(dateRangeStart.value),
    end: ymd(addDays(dateRangeStart.value, 1)),
    resource: props.resource.name,
    uom: uom.value,
    // party: ["Customer", useSelectedCustomer().value], // TODO: Make it work correctly
  };
});

const credits = useCredits(computed(() => props.resource.name), uom)

const calendarBoundaries = ref({
  start: new Date(new Date().getFullYear(), new Date().getMonth() - 1, 21),
  end: new Date(new Date().getFullYear(), new Date().getMonth() + 1, 7)
})

const unavailabilitiesRes: Resource<booking_resource_slot_t[]> = createResource({
  url: "bookings.ui.api_handlers.resource.get_unavailabilities_for_resource",
});

const unavailabilitiesResParams = computed(() => {
  return {
    start: ymd(calendarBoundaries.value.start),
    end: ymd(addDays(calendarBoundaries.value.end, 1)),
    resource: props.resource.name,
    uom: uom.value
  };
});
unavailabilitiesRes.fetch(unavailabilitiesResParams.value)


const handleMonthChange = (params) => {
  if (!Object.keys(params)) {
    return
  }

  calendarBoundaries.value.start = new Date(params.year, Math.max(params.month - 1, 0), 21)
  calendarBoundaries.value.end = new Date(params.year, Math.min(params.month + 1, 12), 7)
  unavailabilitiesRes.fetch(unavailabilitiesResParams.value)
}

const disabledDates = computed(() => {
  // Parse date strings as local dates to avoid timezone shifts
  // "2025-11-08" should block Nov 8 in all timezones
  return unavailabilitiesRes.data?.map((dateItem: any) => {
    const dateStr = typeof dateItem === 'string' ? dateItem : String(dateItem)
    const [year, month, day] = dateStr.split('-').map(Number)
    return new Date(year, month - 1, day) // month is 0-indexed
  })
})


watch(
  params,
  (params) => {
    if (params) {
      slotsRes.fetch(params);
    }
  },
  {
    immediate: true,
  },
);

// const uoms = computed(() => props.resource.prices?.map((x) => x.from_uom))
// watch(
//   [uom, uoms],
//   () => {
//     if (!uom.value && uoms.value?.length) {
//       uom.value = uoms.value[0];
//     }
//   },
//   { immediate: true },
// );

const loading = computed(() => {
  if (!uom.value) {
    return true;
  }
  return false;
});

const done = () => {
  refreshCart();
  credits.refresh();
};

watch(useCart(), () => {
  if (slotsRes.fetched) {
    slotsRes.reload();
  }
});
</script>

<template>
  <div class="flex flex-wrap gap-4">
    <div class="basis-[200px] grow md:grow-0 flex flex-col gap-4">
      <!-- <FInput class="hidden" v-model="uom" type="select" label="Tarif choisi" :options="uoms" /> -->
      <!-- <FInput class="hidden" v-model="quantity" type="number" label="Nombre de personnes" min="1" /> -->
      <BDatePicker
        :min-date="midnight(new Date())"
        v-model="dateRangeStart"
        @update-month-year="handleMonthChange"
        :disabled-dates="disabledDates"
        />

      <div v-if="credits" class="border border-gray-300 rounded text-sm p-3">
        <span v-html="__('You have <b>{0} credits</b> available.', [credits])" />
      </div>
    </div>
    <div class="basis-[400px] grow p-6 border rounded space-y-4">
      <div class="text-xl font-bold">
        <span>
          {{ __("Available slots") }} <BFormattedDate :date="dateRangeStart" />
          <BSpinner class="inline ms-1" v-if="slotsRes.loading" />
        </span>
      </div>
      <div v-if="slotsRes.loading || loading">
      </div>
      <div v-else-if="slots?.length == 0">
        {{ __("Unfortunately there are no more slots available on") }}
        <BRoughNotation animate :iterations="3" type="underline" color="hsla(0,100%,50%,0.25)">
          <BFormattedDate :date="dateRangeStart" />
        </BRoughNotation>.
      </div>

      <BFeatureWall :soft="resource.calendar_display == 'Show calendar'" :enabled="isGuest() || !hasPermission('p_resources_bookings_allowed')" :redirect_to_login="isGuest()">
        <template #warning v-if="isGuest()">
          <span v-html="__('<u>Log in</u> to book a slot')" />
        </template>
        <BLayoutGrid childSize="160px" class="transition-opacity" :class="(slotsRes.loading || loading) ? 'motion-safe:opacity-50 delay-200' : ''" :inert="loading">
          <BResourceSlot
            v-for="slot in slots"
            @done="done"
            :start="slot.start"
            :end="slot.end"
            :uom="uom"
            :item="resource.item_code"
            :web_item="resource.website_item"
            :quantity="quantity"
            :available="slot.remaining ?? (slot.total_available - slot.number)"
            :isConfirmed="slot.status == 'confirmed'"
            :isInCart="slot.status == 'selected'"
            :bookingId="slot.id"
            :bookingResource="resource"
          />
        </BLayoutGrid>
      </BFeatureWall>
    </div>
  </div>
</template>
