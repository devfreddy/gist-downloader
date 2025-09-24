#!/usr/bin/env python3
"""
GitHub Gists Fetcher with File Downloads

This script fetches all GitHub Gists for a user and downloads all files locally.
Supports both public and private gists (with authentication).
"""

import requests
import json
import os
from typing import List, Dict, Optional
import argparse
from datetime import datetime
import re
from pathlib import Path


class GitHubGistsFetcher:
    def __init__(self, token: Optional[str] = None):
        """
        Initialize the GitHub Gists fetcher.
        
        Args:
            token: GitHub personal access token for authentication (optional)
        """
        self.token = token
        self.base_url = "https://api.github.com"
        self.headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "GitHub-Gists-Fetcher"
        }
        
        if self.token:
            self.headers["Authorization"] = f"token {self.token}"
    
    def _sanitize_filename(self, filename: str) -> str:
        """
        Sanitize filename for filesystem compatibility.
        
        Args:
            filename: Original filename
            
        Returns:
            Sanitized filename safe for filesystem
        """
        # Replace problematic characters
        sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
        # Remove leading/trailing dots and spaces
        sanitized = sanitized.strip('. ')
        # Ensure it's not empty
        if not sanitized:
            sanitized = "unnamed_file"
        return sanitized
    
    def _create_gist_directory(self, gist: Dict, base_dir: str = "gists") -> str:
        """
        Create a directory for a gist with a meaningful name.
        
        Args:
            gist: Gist dictionary
            base_dir: Base directory for all gists
            
        Returns:
            Path to the created gist directory
        """
        # Create base directory if it doesn't exist
        Path(base_dir).mkdir(exist_ok=True)
        
        # Create a meaningful directory name
        gist_id = gist['id']
        description = gist.get('description', '').strip()
        
        if description:
            # Use first 50 chars of description, sanitized
            desc_part = self._sanitize_filename(description)[:50]
            dir_name = f"{gist_id}_{desc_part}"
        else:
            dir_name = gist_id
        
        gist_dir = os.path.join(base_dir, dir_name)
        Path(gist_dir).mkdir(exist_ok=True)
        
        return gist_dir
    
    def fetch_gists(self, username: Optional[str] = None, per_page: int = 100) -> List[Dict]:
        """
        Fetch all gists for a user.
        
        Args:
            username: GitHub username (if None, fetches authenticated user's gists)
            per_page: Number of gists per page (max 100)
            
        Returns:
            List of gist dictionaries
        """
        if username:
            url = f"{self.base_url}/users/{username}/gists"
        else:
            url = f"{self.base_url}/gists"
        
        all_gists = []
        page = 1
        
        while True:
            params = {
                "per_page": per_page,
                "page": page
            }
            
            print(f"Fetching page {page}...")
            response = requests.get(url, headers=self.headers, params=params)
            
            if response.status_code != 200:
                raise Exception(f"API request failed: {response.status_code} - {response.text}")
            
            gists = response.json()
            
            if not gists:  # No more gists
                break
                
            all_gists.extend(gists)
            print(f"Fetched {len(gists)} gists from page {page}")
            
            # Check if there are more pages
            if len(gists) < per_page:
                break
                
            page += 1
        
        return all_gists
    
    def fetch_gist_details(self, gist_id: str) -> Dict:
        """
        Fetch detailed information for a specific gist including content.
        
        Args:
            gist_id: The gist ID
            
        Returns:
            Detailed gist dictionary with file contents
        """
        url = f"{self.base_url}/gists/{gist_id}"
        response = requests.get(url, headers=self.headers)
        
        if response.status_code != 200:
            raise Exception(f"Failed to fetch gist {gist_id}: {response.status_code}")
        
        return response.json()
    
    def download_gist_files(self, gist: Dict, base_dir: str = "gists") -> str:
        """
        Download all files from a gist to local filesystem.
        
        Args:
            gist: Detailed gist dictionary with file contents
            base_dir: Base directory for downloads
            
        Returns:
            Path to the gist directory
        """
        gist_dir = self._create_gist_directory(gist, base_dir)
        
        # Save gist metadata
        metadata = {
            'id': gist['id'],
            'description': gist.get('description'),
            'public': gist.get('public', True),
            'created_at': gist.get('created_at'),
            'updated_at': gist.get('updated_at'),
            'html_url': gist.get('html_url'),
            'git_pull_url': gist.get('git_pull_url'),
            'git_push_url': gist.get('git_push_url'),
            'owner': {
                'login': gist.get('owner', {}).get('login'),
                'html_url': gist.get('owner', {}).get('html_url')
            } if gist.get('owner') else None,
            'comments': gist.get('comments', 0),
            'files_count': len(gist.get('files', {}))
        }
        
        metadata_path = os.path.join(gist_dir, 'gist_metadata.json')
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
        
        # Download each file
        files_downloaded = 0
        for filename, file_data in gist.get('files', {}).items():
            sanitized_filename = self._sanitize_filename(filename)
            file_path = os.path.join(gist_dir, sanitized_filename)
            
            # Get file content
            content = file_data.get('content', '')
            
            # Handle binary files or large files that might be truncated
            if file_data.get('truncated', False):
                print(f"  Warning: File {filename} is truncated, downloading from raw_url...")
                raw_url = file_data.get('raw_url')
                if raw_url:
                    try:
                        response = requests.get(raw_url, headers=self.headers)
                        if response.status_code == 200:
                            content = response.text
                        else:
                            print(f"  Failed to download full content for {filename}")
                    except Exception as e:
                        print(f"  Error downloading {filename}: {e}")
            
            # Write file to disk
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                files_downloaded += 1
                
                # Also save file metadata
                file_metadata = {
                    'original_filename': filename,
                    'sanitized_filename': sanitized_filename,
                    'language': file_data.get('language'),
                    'type': file_data.get('type'),
                    'size': file_data.get('size'),
                    'truncated': file_data.get('truncated', False),
                    'raw_url': file_data.get('raw_url')
                }
                
                metadata_file = os.path.join(gist_dir, f"{sanitized_filename}.metadata.json")
                with open(metadata_file, 'w', encoding='utf-8') as f:
                    json.dump(file_metadata, f, indent=2, ensure_ascii=False)
                    
            except UnicodeEncodeError:
                # Handle binary files
                try:
                    with open(file_path, 'wb') as f:
                        f.write(content.encode('utf-8', errors='ignore'))
                    files_downloaded += 1
                    print(f"  Saved binary file: {sanitized_filename}")
                except Exception as e:
                    print(f"  Failed to save {filename}: {e}")
            except Exception as e:
                print(f"  Failed to save {filename}: {e}")
        
        print(f"  Downloaded {files_downloaded} files to {gist_dir}")
        return gist_dir
    
    def download_all_gists(self, gists: List[Dict], base_dir: str = "gists") -> List[str]:
        """
        Download all gists and their files.
        
        Args:
            gists: List of gist dictionaries (should be detailed gists with content)
            base_dir: Base directory for downloads
            
        Returns:
            List of paths to downloaded gist directories
        """
        downloaded_dirs = []
        
        print(f"\nDownloading {len(gists)} gists to '{base_dir}' directory...")
        
        for i, gist in enumerate(gists, 1):
            print(f"\n[{i}/{len(gists)}] Processing gist: {gist['id']}")
            if gist.get('description'):
                print(f"  Description: {gist['description']}")
            
            try:
                gist_dir = self.download_gist_files(gist, base_dir)
                downloaded_dirs.append(gist_dir)
            except Exception as e:
                print(f"  Error downloading gist {gist['id']}: {e}")
        
        return downloaded_dirs
    
    def save_gists_to_file(self, gists: List[Dict], filename: str = "gists.json"):
        """
        Save gists data to a JSON file.
        
        Args:
            gists: List of gist dictionaries
            filename: Output filename
        """
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(gists, f, indent=2, ensure_ascii=False)
        print(f"Saved {len(gists)} gists metadata to {filename}")
    
    def create_gists_readme(self, gists: List[Dict], readme_path: str = "GISTS_README.md") -> str:
        """
        Create a comprehensive README file with all gists organized by category.
        
        Args:
            gists: List of gist dictionaries
            readme_path: Path for the README file
            
        Returns:
            Path to the created README file
        """
        total_files = sum(len(gist.get('files', {})) for gist in gists)
        public_count = sum(1 for gist in gists if gist.get('public', True))
        private_count = len(gists) - public_count
        
        # Sort gists by last updated (most recent first)
        sorted_gists = sorted(gists, key=lambda g: g.get('updated_at', ''), reverse=True)
        
        # Categorize gists by file types/languages
        categories = {}
        uncategorized = []
        
        for gist in sorted_gists:
            files = gist.get('files', {})
            if not files:
                uncategorized.append(gist)
                continue
            
            # Determine primary language/category
            languages = set()
            file_types = set()
            
            for file_data in files.values():
                lang = file_data.get('language')
                if lang:
                    languages.add(lang)
                
                # Get file extension
                filename = list(files.keys())[0] if files else ''
                ext = Path(filename).suffix.lower()
                if ext:
                    file_types.add(ext)
            
            # Categorize by primary language or file type
            if languages:
                primary_lang = sorted(languages)[0]  # Take first alphabetically for consistency
                category = f"{primary_lang} Scripts"
            elif file_types:
                primary_ext = sorted(file_types)[0]
                category = f"{primary_ext.upper()} Files"
            else:
                category = "Text Files"
            
            if category not in categories:
                categories[category] = []
            categories[category].append(gist)
        
        if uncategorized:
            categories["Uncategorized"] = uncategorized
        
        # Generate README content
        readme_content = f"""# My GitHub Gists Collection

Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Summary
- **Total Gists:** {len(gists)}
- **Total Files:** {total_files}
- **Public Gists:** {public_count}
- **Private Gists:** {private_count}

## Quick Actions
- 🔍 **Need Review:** Look for gists that haven't been updated in a while
- ✏️ **Need Editing:** Check descriptions that are empty or unclear
- 📝 **Documentation:** Add README files to complex gists
- 🔒 **Privacy Check:** Review which gists should be public vs private

---

## Gists by Category

"""
        
        # Add each category
        for category, category_gists in sorted(categories.items()):
            readme_content += f"\n### {category} ({len(category_gists)} gists)\n\n"
            
            for gist in category_gists:
                try:
                    updated = datetime.fromisoformat(gist['updated_at'].replace('Z', '+00:00'))
                    updated_str = updated.strftime('%Y-%m-%d')
                    
                    # Determine if gist is old (more than 6 months)
                    days_old = (datetime.now(updated.tzinfo) - updated).days
                    if days_old > 180:
                        age_indicator = f" 🟡 *({days_old} days old)*"
                    elif days_old > 365:
                        age_indicator = f" 🔴 *({days_old} days old)*"
                    else:
                        age_indicator = ""
                        
                except (ValueError, KeyError):
                    updated_str = "Unknown"
                    age_indicator = ""
                
                description = gist.get('description', '').strip()
                if not description:
                    description = "*No description*"
                    desc_indicator = " 📝 *Needs description*"
                else:
                    desc_indicator = ""
                
                privacy_indicator = "🔒" if not gist.get('public', True) else "🌐"
                
                # List files
                files = gist.get('files', {})
                file_list = []
                for filename, file_data in files.items():
                    lang = file_data.get('language', 'Text')
                    size = file_data.get('size', 0)
                    size_str = f" ({size} bytes)" if size > 0 else ""
                    file_list.append(f"`{filename}`{size_str}")
                
                files_str = ", ".join(file_list) if file_list else "*No files*"
                
                readme_content += f"""#### {privacy_indicator} [{description}]({gist.get('html_url', '#')}){desc_indicator}{age_indicator}

- **ID:** `{gist['id']}`
- **Files:** {files_str}
- **Updated:** {updated_str}
- **Comments:** {gist.get('comments', 0)}

"""
        
        # Add maintenance section
        readme_content += f"""

---

## Maintenance Checklist

### 🔍 Gists That Need Attention

#### Old Gists (6+ months old)
"""
        
        old_gists = []
        very_old_gists = []
        no_description = []
        
        for gist in gists:
            try:
                updated = datetime.fromisoformat(gist['updated_at'].replace('Z', '+00:00'))
                days_old = (datetime.now(updated.tzinfo) - updated).days
                
                if days_old > 365:
                    very_old_gists.append((gist, days_old))
                elif days_old > 180:
                    old_gists.append((gist, days_old))
                    
            except (ValueError, KeyError):
                pass
            
            if not gist.get('description', '').strip():
                no_description.append(gist)
        
        if very_old_gists:
            readme_content += "\n**🔴 Very Old (1+ years):**\n"
            for gist, days in sorted(very_old_gists, key=lambda x: x[1], reverse=True):
                desc = gist.get('description', 'No description')[:50]
                readme_content += f"- [{desc}]({gist.get('html_url')}) - {days} days old\n"
        
        if old_gists:
            readme_content += "\n**🟡 Moderately Old (6+ months):**\n"
            for gist, days in sorted(old_gists, key=lambda x: x[1], reverse=True):
                desc = gist.get('description', 'No description')[:50]
                readme_content += f"- [{desc}]({gist.get('html_url')}) - {days} days old\n"
        
        if no_description:
            readme_content += f"\n#### 📝 Missing Descriptions ({len(no_description)} gists)\n"
            for gist in no_description[:10]:  # Show first 10
                readme_content += f"- [Gist {gist['id']}]({gist.get('html_url')}) - Add description\n"
            if len(no_description) > 10:
                readme_content += f"- *...and {len(no_description) - 10} more*\n"
        
        readme_content += f"""

### 📊 Statistics by Language

"""
        
        # Language statistics
        lang_stats = {}
        for gist in gists:
            for file_data in gist.get('files', {}).values():
                lang = file_data.get('language', 'Unknown')
                lang_stats[lang] = lang_stats.get(lang, 0) + 1
        
        for lang, count in sorted(lang_stats.items(), key=lambda x: x[1], reverse=True):
            readme_content += f"- **{lang}:** {count} files\n"
        
        readme_content += f"""

---

*This README was automatically generated by the GitHub Gists Fetcher script.*

**Legend:**
- 🌐 Public gist
- 🔒 Private gist  
- 📝 Needs description
- 🟡 6+ months old
- 🔴 1+ year old

"""
        
        # Write README file
        with open(readme_path, 'w', encoding='utf-8') as f:
            f.write(readme_content)
        
        return readme_path

    def display_gists_summary(self, gists: List[Dict]):
        """
        Display a summary of the fetched gists.
        
        Args:
            gists: List of gist dictionaries
        """
        print(f"\n{'='*60}")
        print(f"GISTS SUMMARY ({len(gists)} total)")
        print(f"{'='*60}")
        
        total_files = sum(len(gist.get('files', {})) for gist in gists)
        public_count = sum(1 for gist in gists if gist.get('public', True))
        private_count = len(gists) - public_count
        
        print(f"Total Files: {total_files}")
        print(f"Public Gists: {public_count}")
        print(f"Private Gists: {private_count}")
        
        for i, gist in enumerate(gists, 1):
            try:
                created = datetime.fromisoformat(gist['created_at'].replace('Z', '+00:00'))
                updated = datetime.fromisoformat(gist['updated_at'].replace('Z', '+00:00'))
                created_str = created.strftime('%Y-%m-%d %H:%M:%S')
                updated_str = updated.strftime('%Y-%m-%d %H:%M:%S')
            except (ValueError, KeyError):
                created_str = gist.get('created_at', 'Unknown')
                updated_str = gist.get('updated_at', 'Unknown')
            
            print(f"\n{i}. {gist.get('description') or 'No description'}")
            print(f"   ID: {gist['id']}")
            print(f"   Public: {'Yes' if gist.get('public', True) else 'No'}")
            print(f"   Files: {len(gist.get('files', {}))}")
            print(f"   Created: {created_str}")
            print(f"   Updated: {updated_str}")
            print(f"   URL: {gist.get('html_url', 'N/A')}")
            
            # Show file names
            files = gist.get('files', {})
            file_names = list(files.keys())
            if file_names:
                print(f"   File(s): {', '.join(file_names[:3])}")
                if len(file_names) > 3:
                    print(f"            ... and {len(file_names) - 3} more")


def main():
    parser = argparse.ArgumentParser(description="Fetch and Download GitHub Gists")
    parser.add_argument("--token", help="GitHub personal access token")
    parser.add_argument("--username", help="GitHub username (leave empty for authenticated user)")
    parser.add_argument("--output", default="gists.json", help="Output JSON file for metadata")
    parser.add_argument("--download-dir", default="gists", help="Directory to download gist files")
    parser.add_argument("--no-download", action="store_true", help="Skip downloading files, only fetch metadata")
    parser.add_argument("--summary", action="store_true", help="Display gists summary")
    parser.add_argument("--metadata-only", action="store_true", help="Save only metadata JSON, don't download files")
    parser.add_argument("--create-readme", action="store_true", help="Create a comprehensive README with all gists")
    parser.add_argument("--readme-path", default="GISTS_README.md", help="Path for the generated README file")
    
    args = parser.parse_args()
    
    # Try to get token from environment if not provided
    token = args.token or os.getenv('GITHUB_TOKEN')
    
    if not token and not args.username:
        print("Warning: No GitHub token provided. Only public gists will be accessible.")
        print("To fetch private gists, set GITHUB_TOKEN environment variable or use --token")
    
    try:
        fetcher = GitHubGistsFetcher(token)
        
        print("Fetching gists...")
        gists = fetcher.fetch_gists(args.username)
        
        if not args.metadata_only and not args.no_download:
            print("\nFetching detailed content for each gist...")
            detailed_gists = []
            for gist in gists:
                detailed_gist = fetcher.fetch_gist_details(gist['id'])
                detailed_gists.append(detailed_gist)
                print(f"Fetched details for gist: {gist['id']}")
            
            # Download all files
            downloaded_dirs = fetcher.download_all_gists(detailed_gists, args.download_dir)
            print(f"\nDownloaded {len(downloaded_dirs)} gists to '{args.download_dir}' directory")
            
            # Save metadata with full details
            fetcher.save_gists_to_file(detailed_gists, args.output)
            gists = detailed_gists
        else:
            # Save basic metadata only
            fetcher.save_gists_to_file(gists, args.output)
        
        # Display summary if requested
        if args.summary:
            fetcher.display_gists_summary(gists)
        else:
            print(f"\nFound {len(gists)} gists. Use --summary to display detailed information.")
        
        # Create README if requested
        if args.create_readme:
            readme_path = fetcher.create_gists_readme(gists, args.readme_path)
            print(f"\nCreated comprehensive README: {readme_path}")
        
        if not args.no_download and not args.metadata_only:
            print(f"\nAll gist files have been downloaded to the '{args.download_dir}' directory.")
            print("Each gist has its own subdirectory with:")
            print("  - All gist files")
            print("  - gist_metadata.json (gist information)")
            print("  - [filename].metadata.json (individual file metadata)")
            
            if not args.create_readme:
                print(f"\nTip: Use --create-readme to generate a comprehensive overview of all your gists!")
        
    except Exception as e:
        print(f"Error: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())