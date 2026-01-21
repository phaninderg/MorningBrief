"""
LLM analyzer module for Morning Brief system.
Uses Ollama to analyze emails for action items.
"""

import json
import logging
import re
from typing import Dict, Any, Optional
import ollama

logger = logging.getLogger(__name__)


class LLMAnalyzer:
    """Analyzes emails using Ollama LLM to identify action items."""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize LLM analyzer.

        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.ollama_config = config['ollama']
        self.model = self.ollama_config['model']
        self.temperature = self.ollama_config.get('temperature', 0.3)

        # Create Ollama client with host if specified
        host = self.ollama_config.get('host', 'http://localhost:11434')
        self.client = ollama.Client(host=host)

    def analyze_email(self, email: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Analyze an email to determine if it's an action item.

        Args:
            email: Email dictionary with subject, sender, body

        Returns:
            Analysis result dict or None if not an action item
        """
        subject = email.get('subject', '')
        sender = email.get('sender', '')
        body = email.get('body', '')

        logger.debug(f"Analyzing email: {subject[:50]}...")

        # Build prompt
        prompt = self._build_analysis_prompt(subject, sender, body)

        try:
            # Call Ollama
            response = self.client.chat(
                model=self.model,
                messages=[
                    {
                        'role': 'system',
                        'content': 'You are an email analyzer that identifies action items and extracts key information. Always respond in valid JSON format.'
                    },
                    {
                        'role': 'user',
                        'content': prompt
                    }
                ],
                options={
                    'temperature': self.temperature,
                }
            )

            # Parse response
            content = response['message']['content']
            result = self._parse_llm_response(content)

            if result and result.get('is_action_item'):
                logger.info(f"Action item detected: {subject[:50]} - Priority: {result.get('priority')}")
                return result
            else:
                logger.debug(f"Not an action item: {subject[:50]}")
                return None

        except Exception as e:
            logger.error(f"Error analyzing email: {e}", exc_info=True)
            return None

    def _build_analysis_prompt(self, subject: str, sender: str, body: str) -> str:
        """
        Build prompt for LLM analysis.

        Args:
            subject: Email subject
            sender: Email sender
            body: Email body

        Returns:
            Formatted prompt string
        """
        # Truncate body if too long
        max_body_length = 2000
        if len(body) > max_body_length:
            body = body[:max_body_length] + '...'

        prompt = f"""Analyze this email and determine if it requires action from the recipient.

EMAIL DETAILS:
Subject: {subject}
From: {sender}
Body:
{body}

ANALYSIS TASK:
1. Determine if this email requires the recipient to take action (approve something, attend a meeting, complete training, review a document, sign off on something, investigate an issue, respond to a defect, handle a test failure, etc.)
2. If it's an action item, determine the priority level
3. Extract what needs to be done, who requested it, and any deadline mentioned

PRIORITY LEVELS:
- URGENT: Critical issues, production problems, immediate approvals needed, due today
- HIGH: Important approvals, upcoming meetings (within 2 days), time-sensitive tasks
- MEDIUM: Regular tasks, meetings (3-7 days out), review requests, training
- LOW: FYI with optional action, low-priority reviews, informational with minor follow-up

Return your analysis as a JSON object with this exact structure:
{{
    "is_action_item": true/false,
    "priority": "URGENT" | "HIGH" | "MEDIUM" | "LOW",
    "action_description": "brief description of what needs to be done",
    "requester": "who is requesting the action",
    "deadline": "extracted deadline in natural language or null",
    "reasoning": "brief explanation of why this is/isn't an action item"
}}

IMPORTANT: Only return the JSON object, no other text."""

        return prompt

    def _parse_llm_response(self, content: str) -> Optional[Dict[str, Any]]:
        """
        Parse LLM response and extract structured data.

        Args:
            content: Raw LLM response content

        Returns:
            Parsed dict or None if parsing failed
        """
        try:
            # Try to extract JSON from response
            # Sometimes LLM wraps it in markdown code blocks
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                result = json.loads(json_str)

                # Validate required fields
                if 'is_action_item' not in result:
                    logger.error("Missing 'is_action_item' field in LLM response")
                    return None

                # Set defaults for missing fields
                if result['is_action_item']:
                    result.setdefault('priority', 'MEDIUM')
                    result.setdefault('action_description', 'Review and take appropriate action')
                    result.setdefault('requester', 'Unknown')
                    result.setdefault('deadline', None)

                    # Validate priority
                    valid_priorities = ['URGENT', 'HIGH', 'MEDIUM', 'LOW']
                    if result['priority'] not in valid_priorities:
                        logger.warning(f"Invalid priority '{result['priority']}', defaulting to MEDIUM")
                        result['priority'] = 'MEDIUM'

                return result
            else:
                logger.error("No JSON found in LLM response")
                return None

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            logger.debug(f"Raw content: {content}")
            return None
        except Exception as e:
            logger.error(f"Error parsing LLM response: {e}", exc_info=True)
            return None

    def test_connection(self) -> bool:
        """
        Test connection to Ollama and model availability.

        Returns:
            True if connection successful and model available
        """
        try:
            # Check if model is available
            models_response = self.client.list()

            # Extract model names from response
            model_names = []
            if hasattr(models_response, 'models'):
                # ListResponse object with models attribute
                for m in models_response.models:
                    if hasattr(m, 'model'):
                        model_names.append(m.model)
            elif isinstance(models_response, dict) and 'models' in models_response:
                # Dictionary format
                for m in models_response['models']:
                    model_names.append(m.get('model', m.get('name', '')))
            else:
                # Fallback
                model_names = [str(m) for m in models_response]

            if self.model in model_names or any(self.model in name for name in model_names):
                logger.info(f"Ollama connection successful, model '{self.model}' is available")
                return True
            else:
                logger.error(f"Model '{self.model}' not found. Available models: {model_names}")
                return False

        except Exception as e:
            logger.error(f"Failed to connect to Ollama: {e}", exc_info=True)
            return False
