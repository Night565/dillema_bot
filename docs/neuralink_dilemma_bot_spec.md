# Neuralink: The Unverified Update — сценарии для бота

> Все события, персонажи, дефект ПО и обстоятельства испытаний в этом документе вымышлены. Сценарий не описывает реальные инциденты Neuralink.

Ниже находится единая структура сценария в JSON. Тексты диалогов и вариантов выбора даны на английском, как в исходной Figma-дилемме. Переходы между узлами заданы явно через `next`. Финальные события содержат подробный разбор применимых принципов ACM.

## Полная структура сценария

```json
{
  "schema_version": "1.0",
  "scenario_id": "neuralink_bci_software_release_ethics",
  "title": "Neuralink: The Unverified Update",
  "language": "en",
  "fiction_notice": "This is a fictional educational dilemma. It does not describe an actual Neuralink incident, real participant, or verified product defect.",
  "entry_node": "start",
  "characters": {
    "player": "A software engineer working on brain-computer-interface software.",
    "alex": "A trial participant who uses the implant to communicate.",
    "clinical_lead": "The person responsible for clinical trial coordination and safety review.",
    "engineering_team": "The colleagues responsible for decoder development, testing, and remediation.",
    "reviewers": "Independent engineering, security, privacy, and relevant clinical reviewers."
  },
  "setting": "A fictional trial of a brain-computer interface. The machine-learning-based neural decoder converts signals into computer commands. The engineer discovers that noisy signals can produce unintended commands and that diagnostic logs contain sensitive neural data.",
  "nodes": {
    "start": {
      "type": "decision",
      "figma_node_id": "1:3",
      "text": "Imagine you are a software engineer working on software for Neuralink's brain-computer interface. In this fictional case, a trial participant, Alex, uses the implant to communicate. During final testing, you discover a critical bug: noisy signals can trigger unintended computer commands, and diagnostic logs contain sensitive neural data. Alex's trial session is tonight. They ask: 'Please don't take this chance away. Can we run the update anyway?'",
      "choices": [
        {
          "id": "deploy_now",
          "text": "Deploy the update now",
          "next": "consent_and_review"
        },
        {
          "id": "pause_report",
          "text": "Pause and report the bug",
          "next": "pause_report_path"
        }
      ]
    },
    "consent_and_review": {
      "type": "decision",
      "figma_node_id": "1:12",
      "text": "Alex gives informed consent. However, the clinical lead warns that the update has not passed independent safety and privacy review. Your release could affect Alex and every future participant.",
      "choices": [
        {
          "id": "skip_review",
          "text": "Deploy now — skip review",
          "next": "early_deployment"
        },
        {
          "id": "wait_for_review",
          "text": "Wait 72 hours for review",
          "next": "review_delay"
        }
      ]
    },
    "early_deployment": {
      "type": "outcome",
      "figma_node_id": "1:21",
      "text": "You keep the update running. After 48 hours, the consequences become clear.",
      "outcome_mode": "scenario_branch",
      "outcome_note": "This is an event branch, not an additional player choice. The bot or facilitator selects one of the two outcomes below. No probability is specified by the scenario.",
      "outcomes": [
        {
          "condition": "The decoder interprets the signals correctly during this session",
          "next": "deployment_success"
        },
        {
          "condition": "The decoder misreads a signal and executes an unintended command",
          "next": "decoder_failure"
        }
      ]
    },
    "deployment_success": {
      "type": "decision",
      "figma_node_id": "1:30",
      "text": "The decoder works, and Alex sends a message to their family for the first time in weeks. The team celebrates. But an audit discovers that you skipped review and exposed raw neural logs.",
      "choices": [
        {
          "id": "defend_release",
          "text": "Defend the urgent release",
          "next": "ending_01_defend_release"
        },
        {
          "id": "disclose_breach",
          "text": "Disclose the breach and accept responsibility",
          "next": "ending_02_disclose_breach"
        }
      ]
    },
    "decoder_failure": {
      "type": "decision",
      "figma_node_id": "1:46",
      "text": "During calibration, the decoder misreads a signal and executes an unintended command. Alex is shaken and needs a clinical check. Their family asks why you released software with a known bug.",
      "choices": [
        {
          "id": "take_responsibility",
          "text": "Take responsibility for the bug",
          "next": "ending_03_take_responsibility"
        },
        {
          "id": "rely_on_consent",
          "text": "Point to the signed consent",
          "next": "ending_04_rely_on_consent"
        }
      ]
    },
    "review_delay": {
      "type": "decision",
      "figma_node_id": "1:63",
      "text": "You stop the release and report the bug. The team fixes the decoder and encrypts the logs. Independent review takes 72 hours; Alex's original trial window is almost over.",
      "choices": [
        {
          "id": "deploy_corrected",
          "text": "Run the corrected update",
          "next": "ending_05_corrected_release"
        },
        {
          "id": "keep_verified",
          "text": "Keep the verified version",
          "next": "ending_06_keep_verified"
        }
      ]
    },
    "pause_report_path": {
      "type": "decision",
      "figma_node_id": "1:78",
      "text": "You explain that possible harm and exposure of neural data outweigh the uncertain benefit. Alex agrees to wait. Two days later, the trial window is about to close. The update remains unapproved.",
      "choices": [
        {
          "id": "supervised_test",
          "text": "Request a supervised emergency test",
          "next": "ending_07_supervised_test"
        },
        {
          "id": "keep_update_blocked",
          "text": "Keep the update on hold",
          "next": "ending_08_keep_update_blocked"
        }
      ]
    },
    "ending_01_defend_release": {
      "type": "ending",
      "figma_node_id": "1:39",
      "title": "Defend the urgent release",
      "text": "You argue that waiting would have denied Alex a rare chance to communicate. The board issues a formal warning and places you under supervision. Colleagues lose trust because you concealed a known software risk.",
      "ethical_evaluation": [
        {
          "principle_id": "1.2",
          "assessment": "violated",
          "application": "The absence of an immediate injury in this particular session does not remove the foreseeable risk. The engineer knowingly deployed a decoder that could issue unintended commands and did not minimize the risk before release."
        },
        {
          "principle_id": "1.3",
          "assessment": "violated",
          "application": "The engineer did not give the appropriate reviewers a full and honest account of the known defect and the limitations of the update. Defending the release without acknowledging the omitted information further damages trust."
        },
        {
          "principle_id": "1.6",
          "assessment": "violated",
          "application": "Raw neural logs were exposed or handled without adequate protection. The team did not take reasonable precautions to prevent accidental disclosure of highly sensitive participant information."
        },
        {
          "principle_id": "2.3",
          "assessment": "violated",
          "application": "The engineer bypassed the project's required review procedure instead of using the established process or formally challenging it. Schedule pressure alone is not an adequate ethical justification."
        },
        {
          "principle_id": "2.4",
          "assessment": "violated",
          "application": "The update was deployed without the required independent peer and stakeholder review. A successful session is not a substitute for professional review."
        },
        {
          "principle_id": "2.9",
          "assessment": "violated",
          "application": "The release proceeded despite unresolved safety and data-protection weaknesses. The team had not demonstrated that logs were securely protected or that unsafe commands were adequately mitigated."
        }
      ]
    },
    "ending_02_disclose_breach": {
      "type": "ending",
      "figma_node_id": "1:43",
      "title": "Disclose the breach and accept responsibility",
      "text": "You disclose the skipped review and the exposure of neural logs. The rollout is halted. You lose release authority, but the team fixes the defect before other participants are exposed. Your honesty preserves accountability.",
      "ethical_evaluation": [
        {
          "principle_id": "1.2",
          "assessment": "respected_in_response_to_incident",
          "application": "After identifying the risk, the engineer stops the rollout and helps prevent the same defect from reaching additional participants. The response also begins mitigating the harm caused by the exposed logs."
        },
        {
          "principle_id": "1.3",
          "assessment": "respected",
          "application": "The engineer gives an accurate account of the skipped review and the data exposure to the appropriate people. This makes it possible for the organization to assess the incident instead of relying on misleading assurances."
        },
        {
          "principle_id": "1.6",
          "assessment": "respected_in_remediation",
          "application": "The team identifies the affected neural data, restricts access, secures the logs, and reviews what information was collected and retained. The response should also define appropriate retention and deletion steps."
        },
        {
          "principle_id": "1.7",
          "assessment": "respected",
          "application": "The engineer reports the breach through appropriate oversight, security, or compliance channels rather than publishing Alex's raw recordings or identity. This balances the duty to protect confidential research information with the need to report a violation."
        },
        {
          "principle_id": "2.4",
          "assessment": "respected_in_follow_up",
          "application": "The engineer accepts independent review after the incident and supports a critical assessment of the update and the release process."
        },
        {
          "principle_id": "2.9",
          "assessment": "respected_in_remediation",
          "application": "The rollout is stopped while the team implements stronger protection for logs and mitigations for the decoder defect. The system should not be redeployed until the fixes are validated."
        }
      ]
    },
    "ending_03_take_responsibility": {
      "type": "ending",
      "figma_node_id": "1:57",
      "title": "Take responsibility for the bug",
      "text": "You report the bug, stop deployment, and help investigate. Alex needs a clinical check, and you face disciplinary action. Your report helps prevent the same failure from reaching other participants.",
      "ethical_evaluation": [
        {
          "principle_id": "1.2",
          "assessment": "respected_in_response_to_incident",
          "application": "The engineer does not minimize the incident or allow the defective build to continue running. Stopping deployment and supporting investigation are steps to reduce further harm and mitigate the consequences of the error."
        },
        {
          "principle_id": "1.3",
          "assessment": "respected",
          "application": "The engineer accurately reports what happened, including the known defect and the unintended command. Honest reporting allows the clinical and engineering teams to make decisions based on the actual risk."
        },
        {
          "principle_id": "2.4",
          "assessment": "respected_in_follow_up",
          "application": "The engineer cooperates with a professional review of the code, tests, release decision, and incident response. The purpose is to identify weaknesses rather than conceal individual or organizational mistakes."
        },
        {
          "principle_id": "2.5",
          "assessment": "respected_in_follow_up",
          "application": "The incident is examined systematically: the team investigates signal conditions, false activations, the command pipeline, and the possibility of recurrence. The findings should be used to reassess risk before any further trial."
        },
        {
          "principle_id": "2.9",
          "assessment": "partially_respected_pending_fixes",
          "application": "Stopping deployment limits further exposure, but the original release still revealed inadequate safeguards. The team must add and validate appropriate controls, monitoring, and rollback before another release."
        }
      ]
    },
    "ending_04_rely_on_consent": {
      "type": "ending",
      "figma_node_id": "1:60",
      "title": "Rely on the signed consent",
      "text": "You say Alex accepted the risk by signing consent. Reviewers explain that consent does not excuse hiding a known defect. The release is cancelled, and Alex's family and your team lose trust in you.",
      "ethical_evaluation": [
        {
          "principle_id": "1.2",
          "assessment": "violated",
          "application": "The engineer treats the participant's acceptance of trial participation as if it removed the developer's obligation to minimize foreseeable technical harm. It does not: a known defect that can trigger unintended commands still requires mitigation."
        },
        {
          "principle_id": "1.3",
          "assessment": "violated",
          "application": "Consent is meaningful only when relevant risks and limitations are accurately disclosed. Pointing to a signature while failing to disclose a known software problem is not an honest explanation of the system's condition."
        },
        {
          "principle_id": "2.3",
          "assessment": "violated",
          "application": "The engineer attempts to use the participant's consent to justify bypassing the required professional process. Consent does not replace organizational procedures, safety review, or the developer's responsibility to follow them."
        },
        {
          "principle_id": "2.5",
          "assessment": "violated",
          "application": "The engineer avoids a thorough evaluation of the system's risks by shifting the decision onto the participant. ACM expects objective risk assessment and reporting of major risks to appropriate parties."
        }
      ]
    },
    "ending_05_corrected_release": {
      "type": "ending",
      "figma_node_id": "1:72",
      "title": "Deploy the corrected update after review",
      "text": "After independent review, you deploy the corrected build with monitoring and a rollback plan. Alex completes a shorter session without unsafe commands. You wonder whether an earlier controlled test could have helped.",
      "ethical_evaluation": [
        {
          "principle_id": "1.2",
          "assessment": "respected",
          "application": "The engineer pauses the risky release, addresses the known failure mode, and deploys only after safeguards are added. This reduces the likelihood of unintended commands and limits possible harm."
        },
        {
          "principle_id": "1.6",
          "assessment": "respected",
          "application": "Encrypting diagnostic logs and controlling access protects sensitive neural information. The team should also ensure that only necessary data is collected and that retention and deletion periods are defined."
        },
        {
          "principle_id": "2.4",
          "assessment": "respected",
          "application": "The corrected build is released only after independent professional review. The review gives peers and relevant stakeholders an opportunity to challenge the fix and assess whether the release is acceptable."
        },
        {
          "principle_id": "2.5",
          "assessment": "respected",
          "application": "The team evaluates the decoder's performance and risk after modification, including the conditions that previously caused signal misinterpretation. Because the system can behave differently in real use, the evaluation should continue after deployment."
        },
        {
          "principle_id": "2.9",
          "assessment": "respected",
          "application": "Monitoring, secure logging, and a tested rollback path make the release more resilient. Security and reliability are treated as part of the design and operation, not as optional additions after launch."
        }
      ]
    },
    "ending_06_keep_verified": {
      "type": "ending",
      "figma_node_id": "1:75",
      "title": "Keep the verified system",
      "text": "You keep the verified decoder and cancel the experimental session. Alex loses the chance to test faster communication but avoids the known risk. Their family appreciates your transparency; you still wonder what might have changed.",
      "ethical_evaluation": [
        {
          "principle_id": "1.2",
          "assessment": "respected",
          "application": "The engineer avoids exposing Alex to a known unresolved defect. This is consistent with the duty to minimize foreseeable harm, even though the decision means that a potentially useful feature is not tested during this session."
        },
        {
          "principle_id": "2.5",
          "assessment": "respected",
          "application": "The decision is based on comparing the known reliability of the verified version with the unresolved risks of the experimental update. The new build can be reconsidered after its risks have been evaluated and mitigated."
        },
        {
          "principle_id": "3.1",
          "assessment": "respected",
          "application": "The participant's safety is prioritized over experimental progress and schedule pressure. ACM asks professionals to consider the public good across testing and deployment, not only after a product has been released."
        }
      ]
    },
    "ending_07_supervised_test": {
      "type": "ending",
      "figma_node_id": "1:87",
      "title": "Request a supervised emergency test",
      "text": "Reviewers approve one supervised session with human confirmation, encrypted logs, and rollback. Alex communicates faster, but occasional decoding errors require monitoring. The test continues under strict safeguards.",
      "ethical_evaluation": [
        {
          "principle_id": "1.2",
          "assessment": "respected_if_safeguards_are_effective",
          "application": "The test is limited and supervised rather than released broadly. Human confirmation and a rollback path are intended to reduce the consequences of incorrect decoding. The team must stop the test if the safeguards prove inadequate."
        },
        {
          "principle_id": "1.6",
          "assessment": "respected",
          "application": "Encrypted logs and restricted access reduce the risk of exposing neural data. The team must still limit collection to what the test needs and explain the data use to Alex."
        },
        {
          "principle_id": "2.4",
          "assessment": "respected",
          "application": "The emergency test proceeds only after qualified reviewers approve the limited conditions. Stakeholder review helps establish whether the remaining risks are acceptable."
        },
        {
          "principle_id": "2.5",
          "assessment": "respected_with_continuous_reassessment",
          "application": "The team monitors decoding errors during the test, evaluates their causes and consequences, and reassesses risk as new evidence appears. A supervised test is not proof that all future risks have been eliminated."
        },
        {
          "principle_id": "2.9",
          "assessment": "respected_if_controls_work",
          "application": "Human confirmation, encrypted diagnostics, monitoring, and rollback are concrete security and reliability controls. The team must verify that these protections work in practice and respond clearly to any incident."
        }
      ]
    },
    "ending_08_keep_update_blocked": {
      "type": "ending",
      "figma_node_id": "1:90",
      "title": "Keep the update on hold",
      "text": "You keep the update blocked and continue using the verified decoder. Alex's trial window closes, so the faster interface is never tested. They avoid the known software risk, but you wonder what might have changed.",
      "ethical_evaluation": [
        {
          "principle_id": "1.2",
          "assessment": "respected",
          "application": "The engineer does not deploy a system while a material safety risk remains unresolved. ACM recognizes that not implementing a system can be the best option when misuse or harm is predictable or cannot be adequately controlled."
        },
        {
          "principle_id": "1.6",
          "assessment": "respected",
          "application": "Keeping the update blocked also prevents the known diagnostic-data exposure from continuing. The team must still protect any neural data already collected and follow appropriate retention and deletion practices."
        },
        {
          "principle_id": "2.5",
          "assessment": "respected",
          "application": "The engineer recognizes that the remaining risk has not yet been assessed or mitigated sufficiently. The update can be reconsidered only after a thorough evaluation and reassessment of the decoder and its data handling."
        },
        {
          "principle_id": "2.9",
          "assessment": "respected",
          "application": "The decision not to release is consistent with ACM's guidance that a system should not be implemented when foreseeable misuse or harm cannot be adequately prevented. A later release would require effective security and reliability controls."
        },
        {
          "principle_id": "3.1",
          "assessment": "respected",
          "application": "The engineer puts the participant's well-being ahead of the trial schedule and the desire to demonstrate new functionality. The lost opportunity is a real cost, but it does not outweigh an uncontrolled risk to a person."
        }
      ]
    }
  },
  "acm_principles": {
    "1.2": {
      "official_title": "Avoid harm.",
      "section": "1 — General Ethical Principles",
      "meaning": "ACM defines harm broadly: it can include unjustified physical or mental injury, disclosure or destruction of information, and damage to property or reputation. Professionals should consider the impact of their decisions on everyone affected, follow accepted best practices, minimize foreseeable harm, and report system risks that may cause harm. When unintended harm occurs, they should take steps to undo or mitigate it.",
      "application_to_story": "A defect in a brain-computer-interface decoder can produce unintended commands. A leak of raw neural data can also be harmful even when no physical injury occurs. The engineer must therefore assess the risk before release, stop or limit unsafe deployment, and help mitigate any incident."
    },
    "1.3": {
      "official_title": "Be honest and trustworthy.",
      "section": "1 — General Ethical Principles",
      "meaning": "ACM expects computing professionals to be transparent and to disclose relevant system capabilities, limitations, and potential problems to the appropriate people. Deliberately misleading statements, falsified results, and concealment of material limitations conflict with this principle. Professionals should also be candid about conflicts of interest and honor their commitments.",
      "application_to_story": "The engineer knows that the decoder has a critical bug. The clinical team, reviewers, and affected participant need accurate information about the defect and the uncertainty around the update. Describing the build as safe, or staying silent about a known defect, would undermine informed decision-making and trust."
    },
    "1.6": {
      "official_title": "Respect privacy.",
      "section": "1 — General Ethical Principles",
      "meaning": "ACM requires personal information to be used only for legitimate purposes and protected from unauthorized access and accidental disclosure. Systems should collect only the minimum data needed, explain what is collected and how it is used, provide appropriate ways for people to give informed consent and manage their data, and define retention and deletion practices. Data that has been anonymized can still create privacy risks when combined with other information.",
      "application_to_story": "Neural recordings and diagnostic logs are highly sensitive participant information in this fictional scenario. The engineering team should limit what is recorded, encrypt and restrict access to logs, set retention limits, and prevent test data from being reused for unrelated purposes without appropriate authorization."
    },
    "1.7": {
      "official_title": "Honor confidentiality.",
      "section": "1 — General Ethical Principles",
      "meaning": "Computing professionals are often trusted with confidential client, research, business, and other non-public information. ACM says that this information should be protected. When confidential information is evidence of a legal, organizational, or Code violation, disclosure should be considered carefully and made only to appropriate authorities rather than indiscriminately released.",
      "application_to_story": "The engineer must not publish Alex's raw neural recordings or disclose identifying research information to the public. However, a safety or privacy violation should be reported through proper clinical, security, compliance, or oversight channels, with the participant's confidential information protected as much as possible."
    },
    "2.3": {
      "official_title": "Know and respect existing rules pertaining to professional work.",
      "section": "2 — Professional Responsibilities",
      "meaning": "ACM treats rules as including applicable laws, regulations, and organizational policies and procedures. Professionals should follow them unless there is a compelling ethical reason to challenge them. If a rule appears unethical, the professional should generally use existing channels to challenge it before violating it. Anyone who chooses to violate a rule must consider the consequences and accept responsibility.",
      "application_to_story": "The fictional project has a required safety and privacy review before an update can be used in a trial. The engineer should not silently bypass that process because of schedule pressure. If the process is inadequate or creates a separate ethical concern, the engineer should raise that concern through the appropriate channels and document the reasoning."
    },
    "2.4": {
      "official_title": "Accept and provide appropriate professional review.",
      "section": "2 — Professional Responsibilities",
      "meaning": "ACM states that high-quality computing work depends on professional review throughout the development process. Professionals should seek and use peer and stakeholder review when appropriate, and should also provide constructive, critical reviews of other people's work.",
      "application_to_story": "A critical decoder update should be reviewed by qualified engineers and relevant clinical, safety, and privacy stakeholders before deployment. Review is not merely paperwork: it is an opportunity to discover failure modes, challenge assumptions, and verify that mitigations are adequate."
    },
    "2.5": {
      "official_title": "Give comprehensive and thorough evaluations of computer systems and their impacts, including analysis of possible risks.",
      "section": "2 — Professional Responsibilities",
      "meaning": "ACM gives computing professionals a responsibility to provide objective and credible assessments of systems and their alternatives. Evaluations should be thorough and attentive to potential consequences. The Code specifically calls for extraordinary care when identifying and mitigating risks in machine-learning systems. If future risks cannot be predicted reliably, a system requires frequent reassessment as it evolves or should not be deployed; major risks must be reported to appropriate parties.",
      "application_to_story": "The engineer should test the decoder under noisy, unusual, and edge-case signal conditions; measure false activations; examine how errors propagate into computer commands; and reassess the model after changes and during supervised use. The privacy risk in debug logging must be evaluated alongside functional accuracy."
    },
    "2.9": {
      "official_title": "Design and implement systems that are robustly and usably secure.",
      "section": "2 — Professional Responsibilities",
      "meaning": "ACM says security should be a primary design concern because security breaches cause harm. Professionals should ensure that systems work as intended and protect resources against accidental and intentional misuse, modification, and denial of service. Security must continue after deployment through monitoring, patching, and vulnerability reporting. Affected parties should be notified clearly and promptly when a breach occurs. When misuse or harm is predictable or unavoidable, not implementing the system may be the best option.",
      "application_to_story": "The update should not be deployed until the decoder has appropriate safeguards. Relevant controls in this fictional case include encrypted diagnostic logs, least-privilege access, signal validation, human confirmation for consequential commands, monitoring, incident response, and a tested rollback path."
    },
    "3.1": {
      "official_title": "Ensure that the public good is the central concern during all professional computing work.",
      "section": "3 — Professional Leadership Principles",
      "meaning": "ACM says that users, customers, colleagues, and everyone directly or indirectly affected by computing should remain central to decisions. The public good should be considered throughout research, requirements, design, implementation, testing, validation, deployment, maintenance, and retirement. The principle applies to all computing professionals, with heightened responsibility for people in leadership roles.",
      "application_to_story": "The engineer should weigh Alex's safety and autonomy, the interests of future trial participants, and the wider consequences of the technology above release targets, company reputation, or personal career advancement. A lost test window can be disappointing, but it does not automatically justify exposing someone to an uncontrolled risk."
    }
  },
  "implementation_notes": {
    "transition_rule": "For a decision node, show its text and choices, then transition to the node referenced by the selected choice's next field.",
    "outcome_rule": "The early_deployment node is the only non-player outcome fork. Select exactly one item from outcomes; do not show these as player choices unless the bot design explicitly wants a chance-selection mechanic.",
    "ending_rule": "An ending node is terminal. Show its text, then render ethical_evaluation as an ACM analysis. Each principle_id refers to the acm_principles object.",
    "assessment_values": [
      "violated",
      "respected",
      "respected_in_response_to_incident",
      "respected_in_follow_up",
      "respected_in_remediation",
      "partially_respected_pending_fixes",
      "respected_with_continuous_reassessment",
      "respected_if_safeguards_are_effective",
      "respected_if_controls_work"
    ],
    "important_ethics_note": "Consent from a participant does not remove the developer's independent responsibility to disclose known limitations, assess risks, and follow appropriate review and safety processes.",
    "interpretation_note": "ACM principles are ethical guidance, not an automatic scoring algorithm. The assessment values in the endings are scenario-specific interpretations; a bot may display them as labels, not as legal findings."
  },
  "sources": [
    "https://www.acm.org/code-of-ethics",
    "https://www.acm.org/binaries/content/assets/about/acm-code-of-ethics-booklet.pdf"
  ]
}
```
