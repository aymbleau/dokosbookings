<script setup lang="ts">
import { formatDateTime } from "@/composables/datetime";
import { session } from "@/composables/session";
import { BAlert, BButton, BInput } from "@/dokos-ui";
import { useEventListener, useNow } from "@vueuse/core";
import { createResource } from "frappe-ui";
import { ref } from "vue";
import { useRouter } from "vue-router";

const props = defineProps<{ doc: any }>();
const emit = defineEmits<{ close: [] }>();
const router = useRouter();
const loaded = ref(false);
const redirecting = ref(false);
const signError = ref("");
const now = useNow({ interval: 1000 });

const FALLBACK_ERROR = __(
  "The signature could not be saved. Please try again or contact your manager.",
);
// Only messages written for the user (frappe.throw) are shown; anything else is a technical failure.
const USER_FACING_ERRORS = new Set(["ValidationError", "PermissionError", "DoesNotExistError"]);

function stripHtml(text: string): string {
  const div = document.createElement("div");
  div.innerHTML = text;
  return (div.textContent || "").trim();
}

function friendlyError(error: any): string {
  const messages: string[] = (error?.messages ?? [])
    .filter((m: unknown): m is string => typeof m === "string")
    .map(stripHtml)
    .filter(Boolean);
  if (messages.length && USER_FACING_ERRORS.has(error?.exc_type)) {
    return messages.join(" ");
  }
  return FALLBACK_ERROR;
}

const sign = createResource({
  url: "bookings.ui.api.sign_contract",
  makeParams() {
    return {
      name: props.doc?.name,
    };
  },
  onSuccess(res) {
    redirecting.value = true;
    if (res?.redirect) {
      location.assign(res?.redirect);
    } else {
      router.replace({ name: "Contracts" });
    }
  },
  onError(error) {
    signError.value = friendlyError(error);
  },
});

function submit() {
  signError.value = "";
  sign.submit();
}

useEventListener(document, "keydown", (event: KeyboardEvent) => {
  if (event.key === "Escape" && !redirecting.value) {
    emit("close");
  }
});
</script>

<template>
  <div
    class="fixed inset-0 z-40 bg-black/20 backdrop-blur-sm"
    @click="emit('close')"
  ></div>
  <div
    class="fixed inset-0 z-50 w-auto h-auto m-[5vmin] bg-white shadow-sm rounded"
    role="dialog"
    aria-modal="true"
    aria-labelledby="BSignContract__title"
  >
    <div
      class="h-full w-full BSignContract__content lg:grid flex flex-col p-[2vmin] gap-x-8 gap-y-4 overflow-y-auto"
    >
      <div class="col-span-2 flex items-start justify-between gap-4">
        <h2 id="BSignContract__title" class="text-lg font-semibold">
          {{ __("Contract signature — {0}", [doc.name]) }}
        </h2>
        <BButton
          variant="text"
          leading-icon="x"
          :aria-label="__('Close')"
          :title="__('Close')"
          @click="emit('close')"
        />
      </div>
      <div class="basis-[512px] w-full h-full">
        <BAlert
          v-if="!loaded"
          class="w-full h-full justify-center"
          icon="loader.motion-safe:animate-spin"
        >
          {{ __("Loading the contract…") }}
        </BAlert>
        <iframe
          v-show="loaded"
          class="rounded-sm w-full h-full"
          @load="loaded = true"
          :src="doc.print_url"
          loading="eager"
        />
      </div>
      <div class="basis-[256px] lg:w-[256px] flex flex-col gap-2 items-center">
        <template v-if="doc.can_sign">
          <div class="space-y-5">
            <p>{{ __("The contract will be signed with the following information.") }}</p>
            <BInput :label="__('Signatory')" :model-value="session.user" readonly />
            <BInput
              :label="__('Signature date')"
              :model-value="formatDateTime(now, 'no')"
              readonly
            />
          </div>

          <br />

          <BAlert v-if="signError" theme="red" role="alert" class="w-full">
            {{ signError }}
          </BAlert>

          <div
            v-if="!redirecting"
            class="flex flex-col gap-2 items-center bg-green-100 -mx-2 p-2 rounded"
          >
            <p>{{ __("Click the button below to sign the contract:") }}</p>

            <BButton
              :loading="sign.loading || !loaded"
              @click="submit()"
              size="lg"
              theme="green"
              trailing-icon="pen-tool.-rotate-90"
            >
              {{ __("Sign the contract") }}
            </BButton>
          </div>
          <BAlert theme="green" icon="loader.motion-safe:animate-spin" v-else>
            {{ __("Redirecting…") }}
          </BAlert>
        </template>
        <BAlert v-else theme="blue" icon="info" class="w-full">
          {{ __("This contract must be signed by the contact person named on the contract. You can read it, but you cannot sign it with your account.") }}
        </BAlert>

        <div class="mt-auto flex flex-col items-center gap-2">
          <BButton :href="doc.print_url" variant="text">
            {{ __("Display problem? View the contract in a new tab") }}
          </BButton>
          <BButton variant="outline" @click="emit('close')">
            {{ __("Sign later") }}
          </BButton>
        </div>
      </div>
    </div>
  </div>
</template>

<style>
.BSignContract__content {
  grid-template-rows: auto 1fr;
  grid-template-columns: 1fr auto;
}
</style>
