<script setup lang="ts">
import { createResource } from "frappe-ui";
import { ref } from "vue";
import { BButton, BTextEditor } from "@/dokos-ui";
import { session, getSessionUserInfo } from "@/composables/session";

const props = defineProps<{ id: string, doctype: string }>();
const emit = defineEmits(['refreshList'])

const addComment = ref(false);
const comment = ref("");

const userInfo = getSessionUserInfo()

const updateValue = (new_comment) => {
	comment.value = new_comment;
}

const add_comment = createResource({
	url: "frappe.templates.includes.comments.comments.add_comment",
	onSuccess(res) {
		if (!res.exc) {
			addComment.value = false;
			comment.value = "";
		}
		emit('refreshList');
	}
});

const sendComment = async() => {
	await add_comment.fetch({
		comment_by: userInfo.data[session.user]["fullname"],
		comment_email: session.user,
		comment: comment.value,
		reference_doctype: props.doctype,
		reference_name: props.id,
		comment_type: "Comment",
		route: "/bookings-ui",
	})
}


</script>

<template>
	<div>
		<BButton as="button" theme="blue" variant="soft" class="self-start mb-2" @click="addComment = !addComment" v-show="!addComment">
			{{ __("Add a comment") }}
		</BButton>

		<div>
			<BTextEditor :model-value="comment" v-show="addComment" @update:model-value="updateValue"/>
		</div>

		<BButton as="button" theme="blue" variant="soft" class="self-start mb-2 mt-5" @click="sendComment" v-show="addComment">
			{{ __("Send") }}
		</BButton>
	</div>
</template>