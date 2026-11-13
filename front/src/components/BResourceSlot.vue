<script setup lang="ts">
import { cancelBooking } from "@/composables/bookings";
import {
  formatDate,
  formatDateTime,
  formatDateTimeRange,
  formatTime,
  ymd,
} from "@/composables/datetime";
import { enqueue } from "@/composables/requestQueue";
import { useBookingCustomForm } from "@/composables/useBookingCustomForm";
import { useCredits } from "@/composables/useCredits";
import { BButton, BMicroChip, BMicroChipGroup } from "@/dokos-ui";
import { booking_resource_t } from "@/types";
import { createResource, Dialog as FDialog, FeatherIcon } from "frappe-ui";
import { computed, ref, toRef, watch } from "vue";
import BFormattedSeats from "./BFormattedSeats.vue";
import BResourceSlotCustomForm from "./BResourceSlotCustomForm.vue";

const props = defineProps<{
  refDate?: Date;
  quantity?: number | string;
  available?: number;
  item: string;
  web_item: string;
  uom: string;
  start: string;
  end: string;
  isConfirmed?: boolean;
  isInCart?: boolean;
  bookingId?: string;
  bookingResource?: booking_resource_t;
}>();

const queued = ref(false);
const showPopup = ref(false);
const showCustomForm = ref(false);

const emits = defineEmits<{
  done: [];
}>();

const onSuccess = () => {
  queued.value = false;
  emits("done");
};
const onFailure = onSuccess;

const resBook = createResource({
  url: "bookings.ui.api.book_new_slot",
});

const customForm = useBookingCustomForm(toRef(props, "bookingResource"));

const resRemoveFromCart = createResource({
  url: "bookings.ui.api.remove_booked_slot",
});

const credits = useCredits(computed(() => props.bookingResource?.name || ""), toRef(props, "uom"));

const availableActions = computed<action_t[]>(() => {
  const out: action_t[] = [];
  if (props.available) {
    out.push("book");
  }
  if (props.isInCart) {
    out.push("uncart");
  }
  if (props.isConfirmed) {
    out.push("cancel");
  }
  if (credits.value && props.available) {
    out.push("credits");
  }
  return out;
});

async function book({ with_credits = false } = {}) {
  await resBook.fetch({
    start: props.start,
    end: props.end,
    web_item: props.web_item,
    uom: props.uom,
    // quantity: (+props.quantity) || 1, // TODO
    skip_cart: true, // In the new flow, skipping the cart is not supported
    with_credits,
    extras: customForm.values,
  });
}

async function cancel() {
  await cancelBooking.fetch({ id: props.bookingId });
}

async function removeFromCart() {
  await resRemoveFromCart.fetch({ name: props.bookingId });
}

async function _doAction(action?: action_t) {
  if (
    overrideBookWithCustomForm.value &&
    (action == "book" || action == "credits")
  ) {
    showPopup.value = true;
    showCustomForm.value = true;
    return;
  }

  if (action == "@choose") {
    showPopup.value = true;
  } else if (action == "uncart") {
    return enqueue(removeFromCart);
  } else if (action == "cancel") {
    return enqueue(cancel);
  } else if (action == "book") {
    return enqueue(book);
  } else if (action == "credits") {
    return enqueue(() => book({ with_credits: true }));
  } else {
    assertUnreachable(action);
  }
}

function _validateAction(action?: action_t) {
  const actions = availableActions.value;
  if (action && actions.includes(action)) {
    return action;
  } else if (actions.length == 1 && actions.includes("book")) {
    return "book"; // default action is "book"
  } else {
    return "@choose"; // else, always show the popup, even if there is a single option
  }
}

async function act(action?: action_t) {
  showPopup.value = false;
  queued.value = true;
  try {
    await _doAction(_validateAction(action));
    onSuccess();
  } catch (e) {
    onFailure();
  }
}

const start = computed(() => new Date(props.start));
const end = computed(() => new Date(props.end));
const refDate = computed(() => props.refDate || start.value);
const loading = computed(() => {
  return (
    queued.value ||
    resBook.loading ||
    cancelBooking.loading ||
    resRemoveFromCart.loading
  );
});

const overrideBookWithCustomForm = computed(() => {
  if (!customForm.enabled) {
    return false; // no need to override
  }
  if (showCustomForm.value && customForm.valid) {
    return false; // it's the second/final click on the Book button
  }
  return true; // override
});

watch(showPopup, (shown) => {
  if (!shown) {
    showCustomForm.value = false;
  }
});

type action_t = "@choose" | "book" | "uncart" | "cancel" | "credits";

function assertUnreachable(x: never): never {
  throw new Error("Not implemented");
}
</script>

<template>
  <BButton
    class="relative group"
    theme="green"
    :loading="loading"
    @click="act()"
  >
    <template #body>
      <div class="flex flex-col h-full">
        <div>
          <strong class="text-xl font-extrabold">
            {{ formatTime(start) }}
          </strong>
          <span class="text-sm font-semibold truncate">
            &ndash; {{ formatDateTime(end, refDate) }}
          </span>
        </div>
        <template v-if="ymd(start) != ymd(refDate)">
          <i>
            {{ formatDate(start) }}
          </i>
        </template>
      </div>

      <!-- <div
        v-if="isInCart"
        class="bg-orange-800 pointer-events-none invisible group-hover:visible rounded-[inherit] absolute inset-0 text-sm p-2"
      >
        Cliquez pour retirer du panier
      </div> -->

      <BMicroChipGroup class="select-none">
        <BMicroChip
          v-if="available != undefined"
          class="bg-green-900 text-white font-extrabold tabular-nums"
        >
          <BFormattedSeats :n="available" :owned="isConfirmed || isInCart" />
        </BMicroChip>
        <BMicroChip
          v-if="isConfirmed"
          class="bg-blue-900 text-white font-extrabold tabular-nums"
        >
          {{ __("Confirmed") }}
        </BMicroChip>
        <BMicroChip
          v-if="isInCart"
          class="bg-red-900 text-white font-extrabold tabular-nums"
        >
          <FeatherIcon
            class="size-[10px] stroke-[4px] translate-x-[1px]"
            name="check"
          />
        </BMicroChip>
        <BMicroChip
          v-if="loading"
          class="bg-gray-900 text-white font-extrabold tabular-nums"
        >
          <FeatherIcon
            class="size-[10px] stroke-[4px] animate-spin"
            name="refresh-cw"
          />
        </BMicroChip>
      </BMicroChipGroup>
    </template>
  </BButton>
  <FDialog v-model="showPopup" :options="{ title: __('Manage my booking') }">
    <template #body-content>
      <div class="flex flex-wrap flex-col items-start gap-2">
        <div>
          {{ formatDateTimeRange(start, end, "no") }}
        </div>
        <hr />
        <div
          class="flex flex-col gap-2 w-full"
          v-if="customForm.enabled && showCustomForm"
        >
          <BResourceSlotCustomForm :customForm="customForm" />
        </div>
        <BButton
          v-if="availableActions.includes('credits')"
          @click="act('credits')"
          theme="green"
          leading-icon="plus-circle"
          size="lg"
        >
          {{ __("Book using credits") }}
        </BButton>
        <BButton
          v-if="availableActions.includes('book') && !(isConfirmed || isInCart)"
          @click="act('book')"
          theme="blue"
          leading-icon="shopping-bag"
          size="lg"
        >
          {{ __("Book this slot") }}
        </BButton>
        <BButton
          v-if="availableActions.includes('book') && (isConfirmed || isInCart)"
          @click="act('book')"
          theme="blue"
          leading-icon="shopping-bag"
          size="lg"
        >
          {{ __("Book this slot again") }}
        </BButton>
        <BButton
          v-if="availableActions.includes('uncart')"
          @click="act('uncart')"
          theme="orange"
          leading-icon="minus-square"
          size="lg"
        >
          {{ __("Remove from my cart") }}
        </BButton>
        <BButton
          v-if="availableActions.includes('cancel')"
          @click="act('cancel')"
          theme="red"
          leading-icon="x-octagon"
          size="lg"
        >
          {{ __("Cancel my booking") }}
        </BButton>
      </div>
    </template>
  </FDialog>
</template>
