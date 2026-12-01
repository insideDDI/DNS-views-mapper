# Database dump script

### Requirements

- python3.11
- python poetry or pip
- install requirements from imports 

### Configuration: 

Create `config.yaml` file with following example:
```yaml
hostname: localhost
username: root
password: dbpassword
database: dbname
```

### Usage 

Start the script with python

 ```bash
 $ python ipam_database_dump.py 
 ```

The script will process all tables in the database according to table prefixes and store output in .csv 
