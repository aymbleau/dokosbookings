<script setup lang="ts">
import {
  formatDate,
  formatRangeInDays,
  midnight,
  ymdhms,
} from "@/composables/datetime";
import { isGuest } from "@/composables/session";
import { useBookingCustomForm } from "@/composables/useBookingCustomForm";
import { refreshCart } from "@/composables/useCart";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { BButton, BDatePicker, BIconCard } from "@/dokos-ui";
import { booking_resource_t } from "@/types";
import { createResource } from "frappe-ui";
import { computed, nextTick, onMounted, ref, toRef, watch } from "vue";
import BResourceSlotCustomForm from "./BResourceSlotCustomForm.vue";
import BFeatureWall from "./util/BFeatureWall.vue";

const props = defineProps<{ resource: booking_resource_t }>();
const uom = defineModel<string>("uom");
// const quantity = defineModel<number>("quantity", { default: 1 });

const bookingStart = defineModel<Date>("bookingStart", {
  default: () => null && new Date(),
  required: false,
});
const bookingEnd = defineModel<Date>("bookingEnd", {
  default: () => null && new Date(),
  required: false,
});

const justBooked = ref(false);

const vRange = computed({
  get() {
    if (!bookingStart.value || !bookingEnd.value) {
      return null;
    } else {
      return [bookingStart.value, bookingEnd.value];
    }
  },
  set(v) {
    if (!v || ymdhms(v[0]) == ymdhms(v[1])) {
      [bookingStart.value, bookingEnd.value] = [null, null];
    } else {
      [bookingStart.value, bookingEnd.value] = [
        midnight(v[0] || v[1]),
        midnight(v[1] || v[0]),
      ];
    }
  },
});

onMounted(() => {
  vRange.value = vRange.value; // Ensure midnight
});

const resBook = createResource({
  url: "bookings.ui.api.book_new_slot",
});

const customForm = useBookingCustomForm(toRef(props, "resource"));

async function book() {
  await resBook.fetch({
    start: bookingStart.value,
    end: bookingEnd.value,
    web_item: props.resource.website_item,
    uom: uom.value,
    // quantity: (+props.quantity) || 1, // TODO
    skip_cart: true, // TODO
    with_credits: false, // TODO
    customer: useSelectedCustomer().value,
    extras: customForm.values,
  });
  vRange.value = null;
  refreshCart();
  nextTick(() => {
    justBooked.value = true;
  });
}

watch(vRange, () => {
  justBooked.value = false;
});
</script>

<template>
  <div class="flex flex-wrap gap-4 justify-center">
    <div class="basis-[400px] max-md:grow flex flex-col gap-4">
      <BDatePicker
        range
        multi-calendars
        :min-date="midnight(new Date())"
        v-model="vRange"
      />
    </div>
    <BFeatureWall
      :enabled="isGuest()"
      class="basis-[400px] grow p-6 border rounded flex flex-col gap-4"
    >
      <template #warning>
        <span v-html="__('<u>Log in</u> to book this slot')" />
      </template>
      <BIconCard v-if="!vRange" icon="help-circle">
        {{ __("Click on the calendar to select a start date then an end date.") }}
      </BIconCard>

      <BIconCard v-if="vRange" icon="calendar">
        <div class="space-y-2">
          <strong> {{ __("Selected dates") }} </strong>
          <div class="text-2xl">
            {{ __("From", null, "Date range start") }}
            <span>
              <span class="font-medium">{{
                formatDate(bookingStart, { month: "long" })
              }}</span>
            </span>
            <br />
            {{ __("to", null, "Date range end") }}
            <span>
              <span class="font-medium">{{
                formatDate(bookingEnd, { month: "long" })
              }}</span>
            </span>
            <!-- {{ formatDateTimeRange(bookingStart, bookingEnd) }} -->
          </div>
          <div class="font-semibold text-sm">
            {{ __("That is {0}", [formatRangeInDays(bookingStart, bookingEnd, true)]) }}
          </div>
        </div>
      </BIconCard>

      <BResourceSlotCustomForm v-if="vRange" :customForm="customForm" />

      <BButton
        v-if="vRange && customForm.valid"
        @click="book"
        :loading="resBook.loading"
        size="xl"
        theme="black"
        trailing-icon="arrow-right"
      >
        {{ __("Add this slot to my cart") }}
      </BButton>

      <BButton
        v-if="justBooked"
        :to="{ name: 'Cart' }"
        size="xl"
        theme="green"
        trailing-icon="check"
      >
        <span>
          <span class="bg-white/20 px-2 py-1 rounded-full">{{ __("Added!") }}</span>
          {{ __("View my cart") }}
        </span>
      </BButton>

      <!-- <BResourceSlot v-if="vRange" @done="refreshCart" :start="bookingStart" :end="bookingEnd" :web_item="resource.website_item" :uom="uom" /> -->
    </BFeatureWall>
  </div>
</template>
