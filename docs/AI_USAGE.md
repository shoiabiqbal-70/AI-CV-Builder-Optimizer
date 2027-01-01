# AI usage

**Student:** Shoaib Iqbal

An AI assistant wrote the first version of the plan, code, tests and documents in this repository. This page discloses how it was used.

| | |
|---|---|
| Tool | Claude (Claude desktop app, by Anthropic) |
| Model | Claude Opus 5.6 |
| Settings | None. No custom instructions or special settings |
| Used for | Project plan, code, tests, prompts, notebooks, documentation, commit messages, pushing and merging branches, starting the evaluation runs, reading the finished CVs line by line, and writing the failure analysis |
| Not used for | Inventing evaluation numbers. The results in `EVAL.md` come only from real runs with a real model (Gemini) |

## Prompts

1. "I'm creating a project, i'm unable to connect claude code with VS code, so here is github repo, "https://github.com/shoiabiqbal-70/AI-CV-Builder-Optimizer.git" you can connect with it, i'm giving you a project detail in pdf, first you have to read pdf carefully line by line, then make detail complete plan, after that i will approve that now you can implement it." (The project brief was attached as a PDF.)
2. "first you need to change the name Emmen Ali to Shoaib Iqbal, and use this"
3. "now you connect with github repo and add everything there with accordung to the plan, make other branches like they asked in assignment. and implement the whole plan, at the end i will add only API keys. also add comment with inline"
4. "it's connected now, please check and procedd `python -m evals.run --cases b1_strong_backend a1_strong_analyst`"
5. "It's on GitHub"
6. "Yes, move it in"
7. "what next?"
8. "i want to use LLM model first"
9. "can grok is fit?"
10. "i'm using gemini api"
11. "neon database:" (Neon's own setup steps were pasted here. They are left out because they contain account IDs.)
12. "i already paste the neon api in .env"
13. "now whats next"
14. "when i click on create cover letter so it's happeding, "The AI model is not responding. Your progress is saved, so please try again." i want you to also add a picture option also they add passport size picture on cv, also add 20 plus professional Cv template which is very strong and also europass cv template."
15. "i want you to select a unique and strong name of this tool and also fix frontend beautifull and like astro website, add every features in this which is very important and new."
16. "commit everything to github"
17. "i have not click on job fact check you can fix this also"
18. "it's completed now?"
19. "Push the new branch"
20. "@Portfolio-02-AI-CV-Builder.pdf now i'm giving you portfolio profile which they instruct us how to do this, so you can read this carefully and check every step we have followed or not?" (The project brief was attached; the folder path is left out.)
21. "Run the evaluation"
22. "Gemini"
23. "have you checked everything? and now it's completed?"
24. "i don't want to use billing and voice"
25. "should we commit now these changes?"
26. "commit now"
27. "yes fix these"
28. "Commit and push"
29. "so now whats remaining accordig to the pdf which is gave you?"
30. "Yes, start now"
31. "Commit and push"
32. "i'm unable to merge"
33. "Merge it for me"
34. "why we are using Langfuse?"
35. "i have create the render account"
36. "which one should i select" (A screenshot was attached.)
37. "its's sucessfully deploy on render"
38. "Yes, fix it now"
39. "Push and merge it"
40. "now you should check the pdf and see everything is completed now?"
41. "Add my prompts"
42. "Correct and push"
43. "Merge it"
44. "please check these are all completed?" (The bonus features section of the brief was pasted here.)
45. "Yes, add them"
46. "Push and merge it"
47. (Only the testing section of the brief was pasted.)
48. "done"
49. (Only the Git and GitHub section of the brief was pasted.)
50. (Only the code quality and AI usage policy sections of the brief were pasted.)
51. "Yes, fix them"
52. "yes commit this and push and merge it"
53. (Only the sections of the brief on error handling, API documentation, deployment and monitoring were pasted.)
54. "continue and complete everything"
55. "Push and merge it"
56. "deployed"
57. (Only the guardrails and evaluation sections of the brief were pasted.)
58. "Push and merge it"
59. "commit them, push the branch"
60. "Merge when green"
61. (Only the functional requirements, evaluation and guardrails sections of the brief were pasted, with the grading note.)
62. "commit these fixes, push the branch"
63. "Merge when green"
64. "continue"
65. "Push both branches"
66. "Commit and push"
67. "is there anything remaining now?"
68. "you can finish these two, "login, reading a job post from a URL""
69. "yes commit this"
70. "whats next?"
71. "Please complete everything"
72. "None" (The answer to whether any Claude settings were changed.)
73. "Commit and push"
74. "yes"
75. "successfully Deploy on Render"
76. "commit"
77. "Push and merge"
78. "i want you to add every option for CV, personal information, skils, education, experience, technical skills, awards, certificate, conference, which is important, so they can add and remove."
79. "yes"
80. "you can add and put everything on your own, also i did not see any detail plan which we have implemented, please also add in this project pdf, and add my name Shoaib Iqbal"
81. "Yes, merge when green"
82. "so everything is completed now?"
83. "you can do everythong one your own"
84. "you can select on your own" (Instead of labelling the remaining claims; 7 were labelled before.)
85. "yes"
86. "Submit with 7 labels"
87. "Yes, merge when green"
88. A line from the Render log: "WARNING JWT_SECRET is not set, so everyone is signed out when the server restarts"
89. "i see there is also mention, "No account needed." could you remove it"
90. "yes"
91. "now you have to carefully review the code and optimized it"
92. "Yes, merge when green"

The prompts are copied word for word, including spelling mistakes. Only what is marked in brackets was left out.

## Chat history

The conversation is in [chat_history.md](chat_history.md). Its first lines say what was left out.

## My own work

This list was drafted by the AI assistant from the chat history and the Git history. It holds only what they show.

- Chose the project, gave the brief, and asked for the plan before the code.
- Decided on Google Gemini with a free key, without billing and without a voice feature.
- Asked for these features: passport photo, 20 and more CV designs, a Europass design, a new name and look, clickable steps, login, a job post from a link, and CV sections that can be added and removed.
- Tried the app and reported problems, such as the failing cover letter and the steps that did not react to a click.
- Compared the project with the brief section by section, and asked for what was missing.
- Set up the accounts and keys for Gemini, Neon, Render and Langfuse, and deployed the app on Render.
- Labelled 7 claims for the check of the judge (the other 5 were labelled by the AI assistant, see `EVAL.md`).
- Decided when each change was committed, pushed and merged.
