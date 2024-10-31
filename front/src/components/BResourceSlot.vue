<script setup lang="ts">
import {
  formatDate,
  formatDateTime,
  formatDateTimeRange,
  formatTime,
  ymd,
} from "@/composables/datetime";
import { enqueue } from "@/composables/requestQueue";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { createResource, Dialog as FDialog } from "frappe-ui";
import { computed, ref } from "vue";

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
}>();

const queued = ref(false);
const showPopup = ref(false);

const emits = defineEmits<{
  done: [];
}>();

const resBook = createResource({
  url: "webshop.webshop.shopping_cart.booking.book_new_slot",
});

const resCancel = createResource({
  url: "erpnext.venue.doctype.item_booking.item_booking.cancel_appointment",
});

const resRemoveFromCart = createResource({
  url: "bookings.ui.remove_booked_slot",
});

const availableActions = computed<action_t[]>(() => {
  const out = [];
  out.push("book");
  if (props.isInCart) {
    out.push("uncart");
  }
  if (props.isConfirmed) {
    out.push("cancel");
  }
  return out;
});

async function book() {
  await resBook.fetch({
    start: props.start,
    end: props.end,
    web_item: props.web_item,
    uom: props.uom,
    // quantity: (+props.quantity) || 1, // TODO
    skip_cart: false, // TODO
    with_credits: false, // TODO
    customer: useSelectedCustomer().value,
  });
  emits("done");
}

async function cancel() {
  await resCancel.fetch({ id: props.bookingId });
  emits("done");
}

async function removeFromCart() {
  await resRemoveFromCart.fetch({ name: props.bookingId });
  emits("done");
}

async function _doAction(action?: action_t) {
  if (action == "@choose") {
    showPopup.value = true;
  } else if (action == "uncart") {
    await enqueue(removeFromCart);
  } else if (action == "cancel") {
    await enqueue(cancel);
  } else if (action == "book") {
    await enqueue(book);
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
  } catch (e) {
    queued.value = false;
    throw e;
  } finally {
    queued.value = false;
  }
}

const start = computed(() => new Date(props.start));
const end = computed(() => new Date(props.end));
const refDate = computed(() => props.refDate || start.value);
const loading = computed(() => {
  return (
    queued.value ||
    resBook.loading ||
    resCancel.loading ||
    resRemoveFromCart.loading
  );
});

type action_t = "@choose" | "book" | "uncart" | "cancel";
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
          Confirmé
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
  <FDialog v-model="showPopup" :options="{ title: 'Gérer ma réservation' }">
    <template #body-content>
      <div class="flex flex-wrap flex-col items-start gap-2">
        <div>
          {{ formatDateTimeRange(start, end, "no") }}
        </div>
        <hr>
        <BButton
          v-if="availableActions.includes('uncart')"
          @click="act('uncart')"
          theme="orange"
          trailing-icon="minus-square"
          size="lg"
        >
          Retirer de mon panier
        </BButton>
        <BButton
          v-if="availableActions.includes('cancel')"
          @click="act('cancel')"
          theme="red"
          trailing-icon="x-octagon"
          size="lg"
        >
          Annuler ma réservation
        </BButton>
        <BButton
          v-if="availableActions.includes('book')"
          @click="act('book')"
          theme="blue"
          trailing-icon="shopping-bag"
          size="lg"
        >
          Réserver ce créneau à nouveau
        </BButton>
      </div>
    </template>
  </FDialog>
</template>
