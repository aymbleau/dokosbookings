<script setup lang="ts">
import { useFixedCalendarWeeks } from "@/composables/settings";
import { BHeader2 } from "@/dokos-ui";
import { booking_resource_t } from "@/types";
import { watchImmediate } from "@vueuse/core";
import { computed, Ref } from "vue";
import BResourceBookingPickerDay from "./BResourceBookingPickerDay.vue";
import BResourceBookingPickerMinute from "./BResourceBookingPickerMinute.vue";
import BResourceBookingPickerWeek from "./BResourceBookingPickerWeek.vue";

const resource = defineModel<booking_resource_t>("resource");
const uom = defineModel<string>("uom");
const dateRangeStart = defineModel<Date>("dateRangeStart");
const bookingStart = defineModel<Date>("bookingStart");
const bookingEnd = defineModel<Date>("bookingEnd");

const price = computed(() => {
  if (!resource.value) return;
  for (const p of resource.value.prices) {
    if (p.from_uom == uom.value) {
      return p;
    }
  }
});

const ensureSetToDate = (reff: Ref<Date>) => () => {
  if (!reff.value) {
    reff.value = new Date()
  }
}

watchImmediate(dateRangeStart, ensureSetToDate(dateRangeStart))

// Opt-in: without it, Week UOMs fall through to the default free-range picker.
const fixedCalendarWeeks = useFixedCalendarWeeks();
</script>

<template>
  <template v-if="!price">
    <!-- no UOM selected -->
  </template>
  <template v-else-if="price.target_type == 'Minute'">
    <BHeader2 class="mb-1"> {{ __("Select your slots") }} </BHeader2>
    <p class="mb-4 text-sm">
        {{ __("Click on a slot to add it to your cart.") }}
    </p>
    <BResourceBookingPickerMinute
      v-model:dateRangeStart="dateRangeStart"
      v-model:uom="uom"
      :resource="resource"
    />
  </template>
  <template v-else-if="price.target_type == 'Week' && fixedCalendarWeeks">
    <BHeader2 class="mb-1"> {{ __("Select your week") }} </BHeader2>
    <BResourceBookingPickerWeek
      v-model:bookingStart="bookingStart"
      v-model:bookingEnd="bookingEnd"
      v-model:uom="uom"
      :resource="resource"
    />
  </template>
  <template v-else-if="price.target_type == 'Month'">
    <BHeader2 class="mb-1"> {{ __("Select your slot") }} </BHeader2>
    <!-- <p class="mb-4 text-sm"></p> -->
    <BResourceBookingPickerMonth
      v-model:bookingStart="bookingStart"
      v-model:bookingEnd="bookingEnd"
      v-model:uom="uom"
      :resource="resource"
    />
  </template>
  <template v-else>
    <BHeader2 class="mb-1"> {{ __("Select your slot") }} </BHeader2>
    <!-- <p class="mb-4 text-sm"></p> -->
    <BResourceBookingPickerDay
      v-model:bookingStart="bookingStart"
      v-model:bookingEnd="bookingEnd"
      v-model:uom="uom"
      :resource="resource"
    />
  </template>
</template>
