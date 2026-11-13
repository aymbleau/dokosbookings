<script setup lang="ts">
import { BAlert, BButton } from "@/dokos-ui";
import { createResource } from "frappe-ui";

const props = defineProps<{
	id?: string;
	title?: string;
	me?: boolean;
	avail?: boolean;
}>();

const show = defineModel<boolean>("show");
const emits = defineEmits(["done"]);

const registerRes = createResource({
	url: "bookings.bookings.doctype.event_slot_booking.event_slot_booking.register_for_slot",
	onSuccess: () => {
		show.value = false;
		emits("done");
	},
	makeParams: () => {
		return {
			slot: props.id,
		}
	},
});
</script>

<template>
	<FDialog
		v-model="show"
		:options="{ title }"
	>
		<template #body-content>
			<div class="space-y-4">
				<BAlert v-if="me" theme="green" icon="check">
					{{ __("You are registered for this event slot.") }}
				</BAlert>

				<slot></slot>

				<div class="flex justify-end flex-wrap-reverse items-center gap-2">
					<BButton
						variant="soft"
						leading-icon="arrow-left"
						@click="show = false"
						class="mr-auto"
					>
						{{ __("Close") }}
					</BButton>

					<!-- <BButton v-if="me" theme="red" size="lg" leading-icon="x">
						Me désinscrire
					</BButton> -->
					<BButton v-if="!me && avail" theme="green" size="lg" leading-icon="check-square" @click="registerRes.fetch()">
						{{ __("Register me") }}
					</BButton>
				</div>
			</div>
		</template>
	</FDialog>
</template>
