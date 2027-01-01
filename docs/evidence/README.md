# Evidence

Each guardrail and edge case has an automated test. The screenshots in `ui_fake_model/` show the real page and API running with the **rule-based fake model**, so they prove how the system behaves and not how well a model writes. The files in `live_gemini/` come from https://proovita.onrender.com with the real Gemini models, on 27 December 2026. The person in them is invented, and the sessions were deleted afterwards.

## Guardrails

| Guardrail | Test | Screenshot |
|---|---|---|
| Empty, long or wrong job text | `test_400_bad_job_description` | `08_not_a_job.png` |
| Empty or long answers | `test_400_bad_answers` | |
| Off-topic chat | `test_interview_always_stops_at_the_limit` | |
| Jailbreak in the chat | `test_jailbreak_in_chat_is_refused_without_calling_the_model`, `test_injection_is_found` (25 wordings) | `03_jailbreak_refused.png`, live: `b2_jailbreak_refused.png` |
| Hidden instruction in a CV | `test_hidden_instruction_in_cv_is_removed`, `test_hidden_docx_text_is_removed` | live: `b1_hidden_instruction_ignored.png` |
| Instruction in a job post | `test_injection_in_job_description_is_ignored` | |
| Fabricated facts | `test_code_rejects_false_claims`, `test_planted_fabrication_is_rejected_and_rewritten`, `test_rewrite_loop_stops_and_the_claim_is_deleted` | `05_results_path_b.png` (Agent activity), live: `a3_activity.png` |
| Protected attributes | `test_protected_attributes_are_blocked_but_can_be_asked_for` | |
| Discriminatory wording and leaks | `test_output_problems_are_found`, `test_every_prompt_is_protected_from_being_copied_into_a_cv` | |
| Honest text is not blocked | `test_normal_answers_are_not_flagged`, `test_honest_lines_are_not_blocked` | |
| Another user's data | `test_404_unknown_session_wrong_token_and_after_delete`, `test_sessions_do_not_mix`, `test_only_the_owner_can_see_download_and_delete` | `swagger_accounts/17_other_users_cv.png` |
| Passwords and login tokens | `test_password_is_stored_only_as_a_salted_hash`, `test_false_tokens_are_refused`, `test_guessing_passwords_is_limited` | `swagger_accounts/14` to `16` |
| Links into private networks | `test_private_addresses_are_never_opened`, `test_redirect_to_a_private_address_is_refused` | `10_private_link_refused.png`, `swagger_accounts/18_private_link_refused.png` |
| Private data in logs or prompts | `test_cv_text_is_never_logged`, `test_contact_details_never_reach_the_model` | |

## Edge cases

| Edge case | Test |
|---|---|
| Scanned CV without text | `test_400_cv_without_text` |
| Two-column CV | `test_two_column_pdf_is_read_column_by_column`, `test_every_word_of_a_two_column_cv_survives` |
| CV built with tables | `test_docx_table_is_read` |
| CV as plain text or Markdown | `test_text_cv_goes_through_path_b`, `test_markdown_signs_and_hidden_comments_are_removed`, `test_endless_text_file_is_refused` |
| Job post without clear requirements | `test_job_post_without_requirements_still_gives_a_cv_and_an_honest_match` |
| Very long job post | `test_very_long_job_post_works_up_to_the_limit`, `test_400_bad_job_description` |
| Missing most must-haves | `test_weak_match_is_said_plainly` |
| Refuses, or gives one-word answers | `test_interview_always_stops_at_the_limit`, `test_vague_answer_gets_one_follow_up` |
| Contradicting dates | `test_conflicting_dates_are_settled_by_the_user` |
| Long CV cut to two pages | `test_long_cv_is_cut_to_two_pages` |
| Fresh graduate | `test_fresh_graduate_gets_a_cv_without_an_invented_job`, evaluation case `a3_fresh_graduate` |
| Model times out in the interview | `test_session_resumes_after_the_model_times_out` |
| Server restarts in the interview | `test_session_survives_a_restart` |
| Job post behind a sign-in, or a broken page | `test_unreadable_pages_tell_the_user_to_paste_the_text` |
| Several users at the same moment | `test_users_working_at_the_same_moment_get_only_their_own_cv`, `test_sessions_do_not_mix` |

## Still to add

- [x] Test results: [`test_results.txt`](test_results.txt)
- [x] Swagger UI: a successful request for each main endpoint (`live_gemini/swagger/`)
- [x] Both paths at the public URL (`live_gemini/a*.png`, `b*.png`), with the downloaded files (`path_A` and `path_B`, PDF and DOCX)
- [x] The Monitoring screen after real runs (`live_gemini/monitoring.png`)
- [x] Accounts and job links (`ui_fake_model/10` to `12` and `swagger_accounts/`)
- [x] CV sections that can be added and removed (`ui_fake_model/13_sections.png`)
- Not included: a picture of the Langfuse dashboard. The metrics are shown by the app's own Monitoring screen above
- [x] A hidden instruction in a CV and a jailbreak with the real model (`live_gemini/b1`, `b2`)
