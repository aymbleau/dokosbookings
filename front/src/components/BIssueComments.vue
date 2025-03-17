<script setup lang="ts">
import { createResource, Avatar } from "frappe-ui";
import { computed } from "vue";
import { formatDateTime } from "@/composables/datetime";
import BNewComment from "./BNewComment.vue"

const props = defineProps<{ id: string }>();


const resource = createResource({
	auto: true,
	url: "bookings.ui.api.get_comments_list",
	cache: ["bookings.ui.api.get_comments_list", `Issue-${props.id}`],
	params: {
		issue_id: props.id
	}
});

const comments = computed(() => resource?.data || []);

</script>

<template>
	<div>
		<BNewComment :id="id" doctype="Issue" @refresh-list="resource.reload()"/>
		<div class="my-5 media" v-for="comment in comments">
			<hr>
			<div class="flex mt-5">
				<Avatar v-if="comment.comment_by" class="flex items-center" :label="comment.comment_by" size="md" />
				<span class="ml-2 title font-weight-bold">
					{{ comment.comment_by }}
				</span>
			</div>
			<div class="comment-content">
				<div class="mb-2 head">
					<span class="time text-xs text-muted">
						{{ formatDateTime(new Date(comment.creation), 'no') }}
					</span>
				</div>
				<div id="{{ comment.name }}" class="content" v-html="comment.content"></div>
			</div>
		</div>
	</div>
</template>