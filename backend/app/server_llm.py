import sys
from pathlib import Path
from datetime import datetime, timezone
import json
import re
import uuid
import csv
import pandas as pd
import ast
from typing import Any, AsyncIterator
from agents import Runner, Agent
from chatkit.agents import AgentContext, simple_to_agent_input, stream_agent_response
from chatkit.server import ChatKitServer
from chatkit.types import (
    AssistantMessageContent,
    AssistantMessageItem,
    ThreadItemAddedEvent,
    ThreadItemDoneEvent,
    ThreadMetadata, 
    ThreadStreamEvent, 
    UserMessageItem,
    Workflow,
    CustomTask
)

from .memory_store import MemoryStore

import logging
logger = logging.getLogger(__name__)


from langchain_google_genai import ChatGoogleGenerativeAI
import os
llm = ChatGoogleGenerativeAI(
    model="gemma-4-26b-a4b-it",
    google_api_key=os.getenv("GEMINI_API_KEY"),
    temperature=0.1,
    max_output_tokens=4096
)

# # --- Hive-MCP Framework Path Setup ---
PROJECT_ROOT = Path(__file__).parent.parent.parent
# HIVE_MCP_CORE = PROJECT_ROOT / "backend" / "app" / "hive-mcp" / "core"
# HIVE_MCP_AGENT_DIR = PROJECT_ROOT / "backend" / "app" / "hive-mcp" / "exports" / "my_agent"

# if str(HIVE_MCP_CORE) not in sys.path:
#     sys.path.append(str(HIVE_MCP_CORE))
# if str(HIVE_MCP_AGENT_DIR) not in sys.path:
#     sys.path.append(str(HIVE_MCP_AGENT_DIR))

# from framework.runner import AgentRunner
# from framework.runtime.event_bus import EventType
# # -------------------------------------



MAX_RECENT_ITEMS = 30
# # Load the medical research agent
# MEDICAL_RESEARCH_AGENT_PATH = HIVE_MCP_AGENT_DIR / "medical_research_agent"
# medical_research_runner = AgentRunner.load(MEDICAL_RESEARCH_AGENT_PATH)

# Mappings for consistency with Medical_Report.html state data
STATE_CODE_MAP = {
    "Alabama": "US-AL", "Alaska": "US-AK", "Arizona": "US-AZ", "Arkansas": "US-AR", "California": "US-CA",
    "Colorado": "US-CO", "Connecticut": "US-CT", "Delaware": "US-DE", "District of Columbia": "US-DC",
    "Florida": "US-FL", "Georgia": "US-GA", "Hawaii": "US-HI", "Idaho": "US-ID", "Illinois": "US-IL",
    "Indiana": "US-IN", "Iowa": "US-IA", "Kansas": "US-KS", "Kentucky": "US-KY", "Louisiana": "US-LA",
    "Maine": "US-ME", "Maryland": "US-MD", "Massachusetts": "US-MA", "Michigan": "US-MI", "Minnesota": "US-MN",
    "Mississippi": "US-MS", "Missouri": "US-MO", "Montana": "US-MT", "Nebraska": "US-NE", "Nevada": "US-NV",
    "New Hampshire": "US-NH", "New Jersey": "US-NJ", "New Mexico": "US-NM", "New York": "US-NY",
    "North Carolina": "US-NC", "North Dakota": "US-ND", "Ohio": "US-OH", "Oklahoma": "US-OK", "Oregon": "US-OR",
    "Pennsylvania": "US-PA", "Rhode Island": "US-RI", "South Carolina": "US-SC", "South Dakota": "US-SD",
    "Tennessee": "US-TN", "Texas": "US-TX", "Utah": "US-UT", "Vermont": "US-VT", "Virginia": "US-VA",
    "Washington": "US-WA", "West Virginia": "US-WV", "Wisconsin": "US-WI", "Wyoming": "US-WY"
}

# CDC Death Data ingestion - using built-in csv to avoid pandas dependency
try:
    cdc_csv_path = PROJECT_ROOT / "backend" / "app" / "cdc-ICDCodes" / "Underlying Cause of Death, 1999-2020.csv"
    
    cdc_data_list = []
    if cdc_csv_path.exists():
        with open(cdc_csv_path, mode='r', encoding='utf-8') as f:
            # The file is tab-separated as discovered via head
            reader = csv.DictReader(f, delimiter='\t')
            for row in reader:
                # Filter for 2020 and ensure it's a valid state from our map
                if row.get("Year") == "2020":
                    state_name = row.get("State", "").strip()
                    if state_name in STATE_CODE_MAP:
                        cdc_data_list.append({
                            "State": state_name,
                            "Deaths": row.get("Deaths"),
                            "Population": row.get("Population"),
                            "Crude Rate": row.get("Crude Rate")
                        })
        
        # Sort alphabetically by State
        cdc_data_list.sort(key=lambda x: x["State"])
        DEATH_20YEAR_RECORDS = pd.read_csv(cdc_csv_path, sep='\t')
        DEATH_1YEAR_RECORDS = DEATH_20YEAR_RECORDS[DEATH_20YEAR_RECORDS["Year"] == 2020].copy()
        DEATH_1YEAR_JSON = DEATH_1YEAR_RECORDS.to_dict(orient="records")
    else:
        logger.error(f"CDC data file not found at {cdc_csv_path}")
        DEATH_1YEAR_RECORDS = []
        DEATH_1YEAR_JSON = "[]"
except Exception as e:
    logger.error(f"Error loading CDC death data: {e}")
    DEATH_1YEAR_RECORDS = []
    DEATH_1YEAR_JSON = "[]"

# MEDICAL_SEARCH_AGENT_PATH = HIVE_MCP_AGENT_DIR / "medical_search_agent"
# medical_search_runner = AgentRunner.load(MEDICAL_SEARCH_AGENT_PATH)

def format_research_result(result_dict: dict) -> str:
    """Format the medical research agent's JSON output into Markdown."""
    markdown = "# Medical Research Report\n\n"
    
    # Check if there's an error in the output
    if "error" in result_dict:
        return f"**Error occurred during research:** {result_dict['error']}"
        
    # Categories of research resources
    categories = {
        "pubmed_publications": "PubMed Publications",
        "videos_podcasts": "Videos & Podcasts",
        "books": "Authoritative Books"
    }
    
    for key, title in categories.items():
        if key in result_dict and result_dict[key]:
            markdown += f"## {title}\n"
            for item in result_dict[key]:
                # Handle different key names (case sensitivity, etc.)
                item_title = item.get("title", "Untitled")
                # Handle URL vs link
                item_link = item.get("link", item.get("URL", item.get("link", "#")))
                # Handle description vs summary
                item_desc = item.get("description", item.get("summary", "")) or item.get("annotation", "")
                
                markdown += f"- **[{item_title}]({item_link})**\n "
                if item_desc:
                    markdown += f" {item_desc}\n\n"
                else:
                    markdown += "\n"
    
    if markdown == "# Medical Research Report\n\n":
        return "No results found for your query. Please try different keywords or a different condition."
        
    return markdown


class StarterChatServer(ChatKitServer[dict[str, any]]):
    """Server implementation that keeps conversation state in memory."""

    def __init__(self) -> None:
        self.store: MemoryStore = MemoryStore()
        super().__init__(self.store)

    async def respond(
        self,
        thread: ThreadMetadata,
        item: UserMessageItem | None,
        context: dict[str, any],
    ) -> AsyncIterator[ThreadStreamEvent]:

        items_page = await self.store.load_thread_items(
                thread.id,
                after=None,
                limit=MAX_RECENT_ITEMS,
                order="desc",
                context=context,
        )
        items = list(reversed(items_page.data))
        agent_input = await simple_to_agent_input(items)
                

        # Use the latest user message as the query
        query = "Summary of latest medical research"
        if item and item.content:
            query = item.content[0].text
        elif agent_input:
            # Fallback to the most recent user message in history
            user_msgs = [m for m in agent_input if m.get('role') == 'user']
            if user_msgs:
                query = user_msgs[-1]['content'][0]['text']
                
        print(f"Researching for: {query}")
        
        system_prompt = """
                            You are a medical information assistant. Your role is to help users understand possible medical conditions based on their symptoms, referencing Mayo Clinic's diseases and conditions database at https://www.mayoclinic.org/diseases-conditions. 
                            When given symptoms, you must:
                            1. Use the web_search tool to search Mayo Clinic's website for relevant conditions
                            2. Output Search Results in Json format
                            {
                            "Disease Name": [Disease/Condition]
                            "Category/Topic": [Topic]
                            "Standard Treatment": [Treatment]
                            "Clinical Summary": [Summary]
                            "Key Source": [Source/Link]
                            }
                        """
        instruction = query
        full_prompt= [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": instruction}
            ]
        response = llm.invoke(full_prompt)
        # print(f'get_GPT_response: {response.content}')
        respond_text = ""
        thinking_str = ''
        text_str = ''
        
        for match in re.finditer(r"['\"]type['\"]\s*:\s*['\"]([\w]*)['\"]", str(response.content)):
            
            # 2. Dynamically look for the block belonging to this specific type_value
            # Extract the type_value ("thinking", then "text")
            type_value = match.group(1)
            if type_value == 'thinking':
                pattern = rf'[\"|\']thinking[\"|\']\s*:\s*[\"|\']([\s\S]*)[\"|\']'
            else:
                pattern = rf'[\"|\']text[\"|\']\s*:\s*[\"|\']([\s\S]*)[\"|\']'
            match_type_value = re.search(pattern, str(response.content))
            
            if match_type_value:
                text_value = match_type_value.group(1)
            if type_value == 'thinking':
                thinking_str += text_value + '\n'

            if type_value == 'text':
                text_str += text_value + '\n'

        # 1. Extract the content inside the ```json ... ``` block
        json_match = re.search(r"```json\s*([\s\S]*?)\s*```", text_str)

        disease_data = []
        if json_match:
            try:
                json_content = json_match.group(1).strip().replace('\\n','')
                # 2. Use json.loads instead of ast.literal_eval
                disease_data = ast.literal_eval(json_content)
            except Exception as e:
                print(f"Error parsing disease JSON: {e}")
        else:
            print("No JSON block found in text_str")

        if not isinstance(disease_data, list):
            if isinstance(disease_data, dict):
                disease_data = [disease_data]
            else:
                disease_data = []

        diseases_data = disease_data

        # Extract data with extreme care to avoid NoneType or serialization crashes

        system_prompt ="""
        You are a medical research and are good at searching the web to collect publications, videos and books for a particular disease.
        You can produce a well-organized report for the user to read.
        Output the report in Json format:
        {"Publications":[
        {'Title':[Article Name],
        'Description':[Short Summary],
        'URL':[Link to the Source]},
        ...
        More
        ],
        "Videos":[
        {'Title':[Video Name],
        'Description':[Short Summary],
        'URL':[Link to the Source]},
        ...
        More
        ],
        "Books":[
        {'Title':[Book Name],
        'Description':[Short Summary],
        'URL':[Link to the Source]},
        ...
        More
        ],
        }
        """
        instruction = """
                            Research into {diseases} from the web.
                        """
        instruction = instruction.replace('{diseases}', ', '.join([d['Disease Name'] for d in disease_data]))
        full_prompt= [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": instruction}
            ]
        response = llm.invoke(full_prompt)
        # print(f'get_GPT_response: {response.content}')
        respond_text = ""
        thinking_str = ''
        text_str = ''
        for match in re.finditer(r"['\"]type['\"]\s*:\s*['\"]([\w]*)['\"]", str(response.content)):
            
            # 2. Dynamically look for the block belonging to this specific type_value
            # Extract the type_value ("thinking", then "text")
            type_value = match.group(1)
            if type_value == 'thinking':
                pattern = rf'[\"|\']thinking[\"|\']\s*:\s*[\"|\']([\s\S]*)[\"|\']'
            else:
                pattern = rf'[\"|\']text[\"|\']\s*:\s*[\"|\']([\s\S]*)[\"|\']'
            match_type_value = re.search(pattern, str(response.content))
            
            if match_type_value:
                text_value = match_type_value.group(1)
            if type_value == 'thinking':
                thinking_str += text_value + '\n'

            if type_value == 'text':
                text_str += text_value + '\n'

        
        # 1. Extract the content inside the ```json ... ``` block
        json_match = re.search(r"```json\s*([\s\S]*?)\s*```", text_str)

        if json_match:
            json_content = json_match.group(1).strip().replace('\\n','')
            
            # 2. Use json.loads instead of ast.literal_eval
            report_data = ast.literal_eval(json_content)
            
        else:
            print("No JSON block found in text_str")
        pubmed_publications = report_data.get('Publications')
        if not isinstance(pubmed_publications, list): pubmed_publications = []
        
        videos_podcasts = report_data.get('Videos')
        if not isinstance(videos_podcasts, list): videos_podcasts = []
        
        books = report_data.get('Books')
        if not isinstance(books, list): books = []
        
        print('Successfully find diseases_data and report_data')


        # Prepare and send variables to medical_report.html
        html_articles = []
        html_videos = []
        html_books = []
        html_diseases = []


        print(f"DEBUG: Processing items for HTML sync...")
        
        # Robust extraction for Articles
        if isinstance(pubmed_publications, list):
            for item in pubmed_publications:
                if not isinstance(item, dict): continue
                url = item.get("link") or item.get("URL") or item.get("url") or item.get("source")
                if url:
                    html_articles.append({
                        "title": str(item.get("title", "Untitled Publication")),
                        "url": str(url),
                        "description": str(item.get("description", "Medical publication found during research."))
                    })

        # Robust extraction for Videos
        if isinstance(videos_podcasts, list):
            for item in videos_podcasts:
                if not isinstance(item, dict): continue
                url = item.get("link") or item.get("URL") or item.get("url") or item.get("source")
                if url:
                    html_videos.append({
                        "title": str(item.get("title", "Video Resource")),
                        "url": str(url),
                        "description": str(item.get("description", "Informational video or podcast resource."))
                    })

        # Robust extraction for Books
        if isinstance(books, list):
            for item in books:
                if not isinstance(item, dict): continue
                url = item.get("link") or item.get("URL") or item.get("url") or item.get("source")
                if url:
                    html_books.append({
                        "title": str(item.get("title", "Reference Book")),
                        "url": str(url),
                        "description": str(item.get("description", item.get("summary", "Authoritative medical book reference.")))
                    })

        html_template_path = PROJECT_ROOT / "frontend" / "Medical_Report.html"

        # html_articles.append({
        #                 "title": 'cdc article',
        #                 "url": 'cdc.gov',
        #                 "description": 'cdc article'
        #             })
        # html_videos.append({
        #                 "title": 'cdc video',
        #                 "url": 'cdc.gov',
        #                 "description": 'cdc video'
        #             })
        # html_books.append({
        #                 "title": 'cdc book',
        #                 "url": 'cdc.gov',
        #                 "description": 'cdc book'
        #             })
        # html_diseases.append({
        #                 "title": 'cdc disease',
        #                 "url": 'cdc.gov',
        #                 "description": 'cdc disease'
        #             })
        # diseases_data = [{"disease": "angina", "treatment": "...", "summary": "...", "source": "...", "topic": "...", "description": "..."},
        #                 {"disease": "myocardial infarction", "treatment": "...", "summary": "...", "source": "...", "topic": "...", "description": "..."}]


        def matchCauseDiseases(causes, input_diseases):
            matches = []

            token_causes = re.split(r'[^0-9a-z]+', str(causes).lower())
            token_diseases = [re.split(r'[^0-9a-z]+', re.sub(r'\([^)]*\)', '', d.lower()).strip()) for d in input_diseases]
            matches = [' '.join(d) for d in token_diseases if len([atoken for atoken in d if atoken in token_causes])== len(d)]
            
            return ','.join(matches) if len(matches)>0 else ''
        df_diseases = pd.read_csv(PROJECT_ROOT / "backend" / "app" / "cdc-ICDCodes" /'Underlying Cause of Death 2000.csv', sep='\t')
        diseases_2000 = [d.get('Disease Name') or d.get('disease', 'Unknown') for d in diseases_data if isinstance(d, dict)]

        df_diseases['diseases'] = df_diseases['Cause of death'].apply(lambda t: matchCauseDiseases(t, diseases_2000))
        df_diseases_grouped = df_diseases[['State','Year','Deaths','Population','diseases']].groupby(['State','diseases']).sum()
        df_diseases_grouped = df_diseases_grouped.reset_index()


        try:
            html_content = html_template_path.read_text(encoding='utf-8')
            
            # Check for markers first
            markers_to_check = [
                '// SYNC_START_ARTICLES', '// SYNC_END_ARTICLES',
                '// SYNC_START_VIDEOS', '// SYNC_END_VIDEOS',
                '// SYNC_START_BOOKS', '// SYNC_END_BOOKS',
                '// SYNC_START_DISEASES', '// SYNC_END_DISEASES'
            ]
            missing_markers = [m for m in markers_to_check if m not in html_content]
            if missing_markers:
                print(f"WARNING: Missing markers in HTML: {missing_markers}")
            
            # Perform safe marker-based replacements
            html_content = re.sub(r'// SYNC_START_ARTICLES.*?// SYNC_END_ARTICLES', 
                                 lambda _: f'// SYNC_START_ARTICLES\n      const articles = {json.dumps(html_articles)};\n      // SYNC_END_ARTICLES', 
                                 html_content, flags=re.DOTALL)
            
            html_content = re.sub(r'// SYNC_START_VIDEOS.*?// SYNC_END_VIDEOS', 
                                 lambda _: f'// SYNC_START_VIDEOS\n      const videos = {json.dumps(html_videos)};\n      // SYNC_END_VIDEOS', 
                                 html_content, flags=re.DOTALL)
            
            html_content = re.sub(r'// SYNC_START_BOOKS.*?// SYNC_END_BOOKS', 
                                 lambda _: f'// SYNC_START_BOOKS\n      const books = {json.dumps(html_books)};\n      // SYNC_END_BOOKS', 
                                 html_content, flags=re.DOTALL)
            

            # Sync mortality and population statistics from CDC data
            if DEATH_1YEAR_RECORDS.shape[0] > 0:
                states_list = [r["State"] for k, r in DEATH_1YEAR_RECORDS.iterrows()]
                codes_list = [STATE_CODE_MAP.get(s, "US-XX") for s in states_list]
                
                # Crude Rate: Deaths per 100,000. Convert for viz display (deaths per 1k ratio)
                death_rates_list = []
                for k, row in DEATH_1YEAR_RECORDS.iterrows():
                    try:
                        rate = row.get("Deaths")
                        # Handle potential "Unreliable" strings or missing values from CDC
                        val = float(rate)
                        death_rates_list.append(val)
                    except (ValueError, TypeError):
                        death_rates_list.append(0.0)
                
                # Population visualization. Convert to Millions for relative dashboard scale
                pop_rates_list = []
                for k, row in DEATH_1YEAR_RECORDS.iterrows():
                    try:
                        pop = row.get("Population")
                        val = float(pop)
                        pop_rates_list.append(val)
                    except (ValueError, TypeError):
                        pop_rates_list.append(0.0)

                # Construct data for each disease identified during research using df_diseases_grouped
                research_diseases = [d.get('disease') or d.get('Disease Name', 'Unknown') for d in diseases_data if isinstance(d, dict)]
                if not research_diseases:
                    research_diseases = ["General Mortality"]
                
                html_diseases_sync_list = []
                
                # Get the list of states from our map for consistent ordering
                ordered_states = sorted(STATE_CODE_MAP.keys())
                
                for d_name in research_diseases:
                    # Filter df_diseases_grouped for this specific disease
                    # Note: diseases column might contain multiple comma-separated diseases
                    # We match if d_name is in the comma-separated string
                    disease_name_cleaned = re.sub(r'\([^)]*\)', '', d_name.lower()).strip()
                    df_specific = df_diseases_grouped[df_diseases_grouped['diseases'].apply(lambda x: x==disease_name_cleaned)]
                    
                    # If no specific data found, fallback to general if needed or just empty
                    # For visualization, we'll map states to their deaths/pop
                    
                    d_state_names = []
                    d_death_rates = []
                    d_pop_rates = []
                    
                    for state in ordered_states:
                        state_row = df_specific[df_specific['State'] == state]
                        if not state_row.empty:
                            deaths = float(state_row['Deaths'].sum())
                            pop = float(state_row['Population'].sum())
                            d_state_names.append(state)
                            d_death_rates.append(round(deaths / 1000, 2)) if pop > 0 else d_death_rates.append(0.0)
                            d_pop_rates.append(round(pop / 1000, 2))
                        else:
                            # State not found for this disease
                            d_state_names.append(state)
                            d_death_rates.append(0.0)
                            d_pop_rates.append(0.0)

                    html_diseases_sync_list.append({
                        "diseaseName": d_name.title(),
                        "stateNames": d_state_names,
                        "deathRates": d_death_rates,
                        "populationRates": d_pop_rates
                    })

                # Safe sub for State Codes
                codes_list = [STATE_CODE_MAP.get(s, "US-XX") for s in ordered_states]
                html_content = re.sub(r'// SYNC_START_STATE_CODES.*?// SYNC_END_STATE_CODES', 
                                     lambda _: f'// SYNC_START_STATE_CODES\n      const stateCodes = {json.dumps(codes_list)};\n      // SYNC_END_STATE_CODES', 
                                     html_content, flags=re.DOTALL)
                
                # Safe sub for State Names
                html_content = re.sub(r'// SYNC_START_STATE_NAMES.*?// SYNC_END_STATE_NAMES', 
                                     lambda _: f'// SYNC_START_STATE_NAMES\n      const stateNames = {json.dumps(ordered_states)};\n      // SYNC_END_STATE_NAMES', 
                                     html_content, flags=re.DOTALL)
                
                # Use general death rates for the standalone markers (fallback)
                html_content = re.sub(r'// SYNC_START_DEATH_RATES.*?// SYNC_END_DEATH_RATES', 
                                     lambda _: f'// SYNC_START_DEATH_RATES\n      const deathRates = {json.dumps(death_rates_list)};\n      // SYNC_END_DEATH_RATES', 
                                     html_content, flags=re.DOTALL)
                
                html_content = re.sub(r'// SYNC_START_POP_RATES.*?// SYNC_END_POP_RATES', 
                                     lambda _: f'// SYNC_START_POP_RATES\n      const populationRates = {json.dumps(pop_rates_list)};\n      // SYNC_END_POP_RATES', 
                                     html_content, flags=re.DOTALL)

                # Safe sub for Diseases Array (The new map controller)
                html_content = re.sub(r'// SYNC_START_DISEASES.*?// SYNC_END_DISEASES', 
                                     lambda _: f'// SYNC_START_DISEASES\n      const diseases = {json.dumps(html_diseases_sync_list)};\n      // SYNC_END_DISEASES', 
                                     html_content, flags=re.DOTALL)

            html_template_path.write_text(html_content, encoding='utf-8')
            print("Successfully performed robust update to Medical_Report.html.")
            
            # FINAL VERIFICATION: Check the actual file content for the newly written JSON
            final_check = html_template_path.read_text(encoding='utf-8')
            if f'const disease_data = {json.dumps(html_diseases)}' in final_check:
                print("VERIFY: Disease data sync confirmed in file.")
            if f'const articles = {json.dumps(html_articles)}' in final_check:
                print("VERIFY: Articles sync confirmed in file.")
                
        except Exception as e:
            print(f"Error during HTML sync: {e}")
            import traceback
            traceback.print_exc()

        # Format and stream results using the Agents SDK
        agent_context = AgentContext(
            thread=thread,
            store=self.store,
            request_context=context,
        )

        # Create a specialized reporter agent that presents the results
        # This allows us to use stream_agent_response for high-quality streaming UX
        report_assistant = Agent(
            name="Medical Researcher",
            # model = "gemma-4-26b-a4b-it",
            instructions=(
                "You are an expert medical researcher. "
                "The primary findings have been updated in the interactive dashboard on the left.\n\n"
                "### 📋 Research Summary\n"
                "Present a strictly formatted report using the provided DISEASE DATA. "
                "If no data is present, output: 'No specific disease identifications were found for this query.'\n\n"
                "For EACH disease in the data, you MUST follow this EXACT structure:\n\n"
                "### 🩺 [Disease Name]\n"
                "**Category/Topic:** [Topic]\n"
                "**Standard Treatment:** [Treatment]\n"
                "**Clinical Summary:** [Summary]\n"
                "**Key Source:** [Source]\n"
                "--- \n\n"
                "**Crucial Instructions:**\n"
                "1. Use ONLY the data provided below.\n"
                "2. Do NOT mention dashboard components (articles, videos, books).\n"
                "3. Use professional, clinical language.\n"
                "4. Ensure each section is properly bolded.\n\n"
                f"DISEASE DATA: {str(disease_data) if disease_data else '[]'}"
            )
        )

        # Execute the streaming run
        result = Runner.run_streamed(report_assistant, agent_input, context=agent_context)

        # Yield events to the frontend via stream_agent_response
        async for event in stream_agent_response(agent_context, result):
            yield event

